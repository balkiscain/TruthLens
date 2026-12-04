"""Opt-in, bounded public-web acquisition. No proxies, cookies or credentials."""

from __future__ import annotations

import http.client
import ipaddress
import math
import re
import socket
import ssl
import threading
from dataclasses import dataclass
from datetime import datetime, timezone
from queue import Empty, Queue
from time import monotonic
from urllib.parse import quote, urljoin, urlsplit, urlunsplit

from app.services.source_text import extract_text

_DNS_SLOTS = threading.BoundedSemaphore(8)
_MAX_URL = 4096
_LABEL = re.compile(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\Z')
_SPECIAL_SUFFIXES = {'localhost', 'local', 'internal', 'home', 'lan', 'onion', 'test', 'invalid'}
_REDIRECTS = {301, 302, 303, 307, 308}
_V4_SPECIAL = tuple(map(ipaddress.IPv4Network, ('192.0.0.0/24', '192.88.99.0/24', '168.63.129.16/32')))
_V6_PUBLIC = ipaddress.IPv6Network('2000::/3')
_V6_SPECIAL = tuple(map(ipaddress.IPv6Network, ('2001::/23', '2001:db8::/32', '2002::/16', '3fff::/20')))


class _Failure(Exception):
    pass


@dataclass(frozen=True)
class SourceContent:
    original_url: str
    final_url: str | None
    status: str
    text: str | None = None
    fetched_at: datetime | None = None
    media_type: str | None = None


@dataclass(frozen=True)
class _Target:
    url: str
    host: str
    port: int
    secure: bool
    path: str


def _valid_url_text(value: str) -> bool:
    return bool(value) and len(value) <= _MAX_URL and not any(
        c.isspace() or ord(c) < 32 or ord(c) == 127 or c in '\\<>"' for c in value
    )


def _target(raw: str) -> _Target:
    raw = raw.strip().partition('#')[0]
    if not _valid_url_text(raw):
        raise _Failure('blocked_url')
    try:
        parts = urlsplit(raw)
        host = parts.hostname
        if parts.scheme not in {'http', 'https'} or not host or '@' in parts.netloc or '%' in host:
            raise ValueError
        secure = parts.scheme == 'https'
        port = 443 if secure else 80
        if parts.port not in (None, port) or parts.netloc.endswith(':'):
            raise ValueError
        try:
            literal = ipaddress.ip_address(host)
        except ValueError:
            if '[' in parts.netloc or ']' in parts.netloc:
                raise ValueError from None
            host = host.encode('idna').decode('ascii').lower().rstrip('.')
            labels = host.split('.')
            if (len(host) > 253 or len(labels) < 2 or labels[-1] in _SPECIAL_SUFFIXES
                    or not any('a' <= c <= 'z' for c in labels[-1])
                    or not all(_LABEL.fullmatch(label) for label in labels)):
                raise ValueError from None
        else:
            host = str(literal)
            if ('[' in parts.netloc) != (literal.version == 6):
                raise ValueError
        authority = f'[{host}]' if ':' in host else host
        path = quote(parts.path or '/', safe="/%:@!$&'()*+,;=-._~")
        query = quote(parts.query, safe="/%?:@!$&'()*+,;=-._~")
        url = urlunsplit((parts.scheme, authority, path, query, ''))
        return _Target(url, host, port, secure, path + ('?' + query if query else ''))
    except (ValueError, UnicodeError):
        raise _Failure('blocked_url') from None


def _remaining(deadline: float) -> float:
    seconds = deadline - monotonic()
    if seconds <= 0:
        raise TimeoutError
    return seconds


def _resolve(host: str, port: int, deadline: float) -> tuple[str, ...]:
    """Getaddrinfo has no portable timeout; bound abandoned resolver threads."""
    if not _DNS_SLOTS.acquire(blocking=False):
        raise _Failure('dns_unavailable')
    result: Queue[tuple[str, ...]] = Queue(maxsize=1)

    def lookup() -> None:
        addresses = ()
        try:
            addresses = tuple(row[4][0] for row in socket.getaddrinfo(
                host + '.', port, type=socket.SOCK_STREAM, proto=socket.IPPROTO_TCP))
        except OSError:
            pass
        finally:
            result.put(addresses)
            _DNS_SLOTS.release()

    try:
        threading.Thread(target=lookup, daemon=True).start()
    except RuntimeError:
        _DNS_SLOTS.release()
        raise _Failure('dns_unavailable') from None
    try:
        return result.get(timeout=_remaining(deadline))
    except Empty:
        raise TimeoutError from None


def _public_address(raw: str) -> bool:
    try:
        address = ipaddress.ip_address(raw)
    except ValueError:
        return False
    if not address.is_global or address.is_multicast or address.is_reserved or '%' in raw:
        return False
    if address.version == 6:
        return address in _V6_PUBLIC and not any(address in net for net in _V6_SPECIAL)
    return not any(address in net for net in _V4_SPECIAL)


def _approved_address(target: _Target, deadline: float) -> str:
    try:
        literal = ipaddress.ip_address(target.host)
    except ValueError:
        addresses = _resolve(target.host, target.port, deadline)
    else:
        addresses = (str(literal),)
    if not addresses:
        raise _Failure('dns_unavailable')
    if not all(_public_address(address) for address in addresses):
        raise _Failure('blocked_address')
    return addresses[0]


def _exchange(target: _Target, address: str, deadline: float, max_bytes: int):
    """Connect to the checked numeric address; keep hostname for Host and TLS."""
    family = socket.AF_INET6 if ':' in address else socket.AF_INET
    sock = socket.socket(family, socket.SOCK_STREAM)
    conn = http.client.HTTPConnection(target.host, target.port)
    response = None
    timer = None

    def abort() -> None:
        try:
            sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass

    try:
        sock.settimeout(_remaining(deadline))
        sock.connect((address, target.port))
        if target.secure:
            sock = ssl.create_default_context().wrap_socket(
                sock, server_hostname=target.host, do_handshake_on_connect=False)
        sock.settimeout(_remaining(deadline))
        timer = threading.Timer(_remaining(deadline), abort)
        timer.daemon = True
        timer.start()
        if target.secure:
            sock.do_handshake()
        conn.sock = sock
        conn.request('GET', target.path, headers={
            'Accept': 'text/html, text/plain', 'Accept-Encoding': 'identity',
            'Connection': 'close', 'User-Agent': 'TruthLens/1.0',
            'Host': f'[{target.host}]' if ':' in target.host else target.host,
        })
        response = conn.getresponse()
        if response.status in _REDIRECTS:
            location, = _headers(response, 'Location') or ('',)
            return location, None, None
        if response.status != 200:
            raise _Failure('http_error')
        types = _headers(response, 'Content-Type')
        if not types or types[0].partition(';')[0].strip().lower() not in {'text/plain', 'text/html'}:
            raise _Failure('unsupported_media_type')
        encoding, = _headers(response, 'Content-Encoding') or ('identity',)
        if encoding.strip().lower() != 'identity':
            raise _Failure('unsupported_encoding')
        if response.getheader('Content-Disposition', '').lower().split(';', 1)[0].strip() == 'attachment':
            raise _Failure('unsupported_media_type')
        lengths = _headers(response, 'Content-Length')
        transfer = _headers(response, 'Transfer-Encoding')
        if transfer and (lengths or not response.chunked):
            raise _Failure('malformed_response')
        if lengths:
            length = lengths[0].strip()
            if not re.fullmatch(r'[0-9]{1,20}', length):
                raise _Failure('malformed_response')
            if int(length) > max_bytes:
                raise _Failure('response_too_large')
        body = response.read(max_bytes + 1)
        _remaining(deadline)
        if len(body) > max_bytes:
            raise _Failure('response_too_large')
        if lengths and not response.chunked and len(body) != int(lengths[0]):
            raise _Failure('malformed_response')
        return None, types[0], body
    finally:
        if timer is not None:
            timer.cancel()
        if response is not None:
            response.close()
        conn.close()
        sock.close()


def _headers(response: http.client.HTTPResponse, name: str) -> list[str]:
    values = response.headers.get_all(name, [])
    if len(values) > 1:
        raise _Failure('malformed_response')
    return values


class PublicSourceFetcher:
    """Fetch a single public page; failures never include remote exception text."""

    def __init__(self, *, timeout: float = 4, max_redirects: int = 3, max_bytes: int = 256 * 1024):
        if (not math.isfinite(timeout) or not 0 < timeout <= 15 or type(max_redirects) is not int
                or not 0 <= max_redirects <= 5 or type(max_bytes) is not int or not 1 <= max_bytes <= 512 * 1024):
            raise ValueError('Invalid source acquisition limits')
        self.timeout = timeout
        self.max_redirects = max_redirects
        self.max_bytes = max_bytes

    def fetch(self, url: str) -> SourceContent:
        deadline = monotonic() + self.timeout
        final = None
        try:
            target = _target(url)
            visited = set()
            for hop in range(self.max_redirects + 1):
                if target.url in visited:
                    raise _Failure('redirect_loop')
                visited.add(target.url)
                address = _approved_address(target, deadline)
                _remaining(deadline)
                final = target.url
                location, content_type, body = _exchange(target, address, deadline, self.max_bytes)
                _remaining(deadline)
                if location is None:
                    media_type, text = extract_text(content_type, body)
                    _remaining(deadline)
                    return SourceContent(url, final, 'ok' if text else 'empty_content', text or None,
                                         datetime.now(timezone.utc), media_type)
                if hop == self.max_redirects:
                    raise _Failure('redirect_limit')
                if not _valid_url_text(location):
                    raise _Failure('invalid_redirect')
                destination = _target(urljoin(target.url, location))
                if target.secure and not destination.secure:
                    raise _Failure('blocked_redirect')
                target = destination
        except _Failure as error:
            status = error.args[0]
        except TimeoutError:
            status = 'timeout'
        except ssl.SSLError:
            status = 'tls_error'
        except http.client.HTTPException:
            status = 'malformed_response'
        except OSError:
            status = 'network_error'
        except (ValueError, RecursionError):
            status = 'malformed_content'
        if monotonic() >= deadline:
            status = 'timeout'
        return SourceContent(url, final, status)
