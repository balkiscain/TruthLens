"""No live sockets: use the actual HTTP parser over deterministic byte streams."""

from io import BytesIO
from threading import Event

import pytest

from app.services import source_acquisition as acquisition


def wire(body=b'', *headers, status='200 OK'):
    return f'HTTP/1.1 {status}\r\n'.encode() + b''.join(h + b'\r\n' for h in headers) + b'\r\n' + body


@pytest.fixture
def transport(monkeypatch):
    def install(*responses, addresses=None):
        calls = []
        pending = iter(responses)
        records = {'first.example.': ('93.184.216.34',), 'second.example.': ('8.8.8.8',)}
        records.update(addresses or {})

        def resolve(host, port, **kwargs):
            calls.append(('dns', host))
            return [(0, 0, 0, '', (address, port)) for address in records[host]]

        class Socket:
            def __init__(self, family, kind):
                self.response = next(pending)

            def settimeout(self, value):
                assert value > 0

            def connect(self, address):
                calls.append(('connect', address))
                if isinstance(self.response, Exception):
                    raise self.response

            def do_handshake(self):
                calls.append(('handshake',))

            def sendall(self, data):
                calls.append(('send', data))

            def makefile(self, *args):
                return self.response if isinstance(self.response, BytesIO) else BytesIO(self.response)

            def close(self):
                pass

            def shutdown(self, how):
                if hasattr(self.response, 'aborted'):
                    self.response.aborted.set()

        class TLS:
            def wrap_socket(self, sock, *, server_hostname, do_handshake_on_connect):
                assert not do_handshake_on_connect
                calls.append(('tls', server_hostname))
                return sock

        monkeypatch.setattr(acquisition.socket, 'getaddrinfo', resolve)
        monkeypatch.setattr(acquisition.socket, 'socket', Socket)
        monkeypatch.setattr(acquisition.ssl, 'create_default_context', TLS)
        return calls
    return install


@pytest.mark.parametrize('url', [
    'file:///tmp/article', 'https://localhost/a', 'https://foo.internal/a', 'http://127.0.0.1/',
    'https://10.0.0.1/', 'https://169.254.169.254/', 'https://[::ffff:127.0.0.1]/',
    'https://[fe80::1]/', 'https://[2002:7f00:1::]/', 'https://224.0.0.1/', 'http://168.63.129.16/',
    'https://user:password@first.example/', 'https://first.example:8443/',
])
def test_tc1_rejects_unsafe_targets_without_network(url, transport):
    calls = transport()
    result = acquisition.PublicSourceFetcher().fetch(url)
    assert result.status in {'blocked_url', 'blocked_address'}
    assert result.final_url is None and result.text is None and not calls


def test_tc1_rejects_mixed_dns_answers(transport):
    calls = transport(addresses={'first.example.': ('93.184.216.34', '10.0.0.1')})
    assert acquisition.PublicSourceFetcher().fetch('https://first.example').status == 'blocked_address'
    assert calls == [('dns', 'first.example.')]


def test_tc1_dns_timeout_does_not_open_socket(transport, monkeypatch):
    calls = transport()
    release = Event()

    def resolve(*args, **kwargs):
        release.wait(1)
        return []

    monkeypatch.setattr(acquisition.socket, 'getaddrinfo', resolve)
    try:
        assert acquisition.PublicSourceFetcher(timeout=0.01).fetch('https://first.example').status == 'timeout'
        assert not calls
    finally:
        release.set()


def test_tc1_http_deadline_aborts_stalled_read(transport):
    class StalledHeaders(BytesIO):
        aborted = Event()

        def readline(self, *args):
            assert self.aborted.wait(2), 'deadline did not shut down the socket'
            return b''

    response = StalledHeaders()
    transport(response)
    result = acquisition.PublicSourceFetcher(timeout=0.2).fetch('https://93.184.216.34/')
    assert result.status == 'timeout' and response.aborted.is_set()


def test_tc1_disallows_private_redirect_after_public_request(transport):
    calls = transport(wire(b'', b'Location: //second.example/internal', status='302 Found'),
                      addresses={'second.example.': ('192.168.0.1',)})
    result = acquisition.PublicSourceFetcher().fetch('https://first.example/start')
    assert result.status == 'blocked_address' and result.final_url == 'https://first.example/start'
    assert [call for call in calls if call[0] == 'connect'] == [('connect', ('93.184.216.34', 443))]
    assert calls[-1] == ('dns', 'second.example.')


def test_tc1_pins_each_hop_and_uses_hostname_for_tls_and_http(transport):
    calls = transport(wire(b'', b'Location: /relative', status='302 Found'),
                      wire(b'', b'Location: https://second.example/final#top', status='307 Redirect'),
                      wire('Café\n'.encode(), b'Content-Type: text/plain; charset=utf-8'))
    original = 'https://first.example/start#section'
    result = acquisition.PublicSourceFetcher().fetch(original)
    assert (result.status, result.original_url, result.final_url, result.text) == (
        'ok', original, 'https://second.example/final', 'Café\n')
    assert [call for call in calls if call[0] == 'connect'] == [
        ('connect', ('93.184.216.34', 443)), ('connect', ('93.184.216.34', 443)), ('connect', ('8.8.8.8', 443)),
    ]
    assert [call[1] for call in calls if call[0] == 'tls'] == ['first.example', 'first.example', 'second.example']
    requests = [call[1] for call in calls if call[0] == 'send']
    assert requests[1].startswith(b'GET /relative HTTP/1.1\r\n')
    assert b'Host: second.example\r\n' in requests[2]
    assert all(b'Authorization:' not in request and b'Cookie:' not in request for request in requests)


@pytest.mark.parametrize(('location', 'max_redirects', 'status'), [
    (b'/next', 0, 'redirect_limit'), (b'/start', 2, 'redirect_loop'),
    (b'http://second.example/a', 2, 'blocked_redirect'), (b'', 2, 'invalid_redirect'),
])
def test_tc1_redirect_limits_and_malformed_redirects(location, max_redirects, status, transport):
    transport(wire(b'', b'Location: ' + location, status='302 Found'))
    assert acquisition.PublicSourceFetcher(max_redirects=max_redirects).fetch('https://first.example/start').status == status


@pytest.mark.parametrize(('response', 'status'), [
    (TimeoutError('hidden'), 'timeout'), (OSError('hidden'), 'network_error'),
    (wire(b'PDF', b'Content-Type: application/pdf'), 'unsupported_media_type'),
    (wire(b'data', b'Content-Type: text/plain', b'Content-Disposition: attachment'), 'unsupported_media_type'),
    (wire(b'zip', b'Content-Type: text/html', b'Content-Encoding: gzip'), 'unsupported_encoding'),
    (wire(b'', b'Content-Type: text/html', b'Content-Length: 99'), 'response_too_large'),
    (wire(b'123456789', b'Content-Type: text/plain'), 'response_too_large'),
    (wire(b'9\r\n123456789\r\n0\r\n\r\n', b'Content-Type: text/plain', b'Transfer-Encoding: chunked'), 'response_too_large'),
    (wire(b'abc', b'Content-Type: text/plain', b'Content-Length: 6'), 'malformed_response'),
    (wire(b'\xff', b'Content-Type: text/plain; charset=utf-8'), 'malformed_content'),
    (b'not HTTP\r\n', 'malformed_response'),
])
def test_tc2_content_and_wire_failures_are_explicit(response, status, transport):
    transport(response)
    result = acquisition.PublicSourceFetcher(max_bytes=8).fetch('https://first.example/article')
    assert result.status == status and result.text is None
    assert 'hidden' not in repr(result)


def test_tc2_readable_text_preserves_unicode_and_tolerates_missing_closers(transport):
    html = ('<head><title>Not article</title></head><nav>Menu</nav><article>'
            '<script>bad()</script><style>hide</style><p>Résultats &amp; mesures.</p>'
            '<blockquote><p>Quoted assertion.</p></blockquote><p hidden>Invisible.</p>'
            '<p>سَجَّلَتْ الجامعة <b>١٠٠</b> اختبار۔')
    transport(wire(html.encode(), b'Content-Type: text/html; charset=utf-8'))
    result = acquisition.PublicSourceFetcher().fetch('https://first.example/article')
    assert result.status == 'ok' and result.media_type == 'text/html'
    assert result.text == 'Résultats & mesures.\nسَجَّلَتْ الجامعة ١٠٠ اختبار۔'
