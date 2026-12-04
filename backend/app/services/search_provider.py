"""Provider-neutral search contract and the optional Tavily adapter."""

from __future__ import annotations

import http.client
import json
import re
from dataclasses import dataclass
from typing import Literal, Protocol

from app.config import Settings, settings
from app.services.evidence_queries import SearchQuery

SearchFailure = Literal['not_configured', 'timeout', 'network_error', 'rate_limited',
                        'authentication_error', 'malformed_response', 'provider_error']


class SearchError(Exception):
    """A safe operational error code; never include provider bodies, queries or keys."""

    def __init__(self, code: SearchFailure):
        self.code = code
        super().__init__(code)


@dataclass(frozen=True)
class SearchHit:
    url: str
    title: str | None = None
    snippet: str | None = None
    published_date: str | None = None
    language: str | None = None
    provider_score: float | None = None
    result_id: str | None = None
    provider_rank: int | None = None
    warnings: tuple[str, ...] = ()


@dataclass(frozen=True)
class SearchResponse:
    hits: tuple[SearchHit, ...]
    request_id: str | None = None
    warnings: tuple[str, ...] = ()


class SearchProvider(Protocol):
    """Return normalized hits or raise SearchError for operational failures."""

    name: str

    def search(self, query: SearchQuery, *, limit: int) -> SearchResponse: ...


_MAX_BODY = 512 * 1024


def _optional_text(value: object) -> str | None:
    return value if isinstance(value, str) and value.strip() else None


def _parse_response(body: bytes, limit: int) -> SearchResponse:
    try:
        payload = json.loads(body)
    except (ValueError, RecursionError):
        raise SearchError('malformed_response') from None
    rows = payload.get('results') if isinstance(payload, dict) else None
    if not isinstance(rows, list):
        raise SearchError('malformed_response')

    hits, invalid = [], False
    for rank, row in enumerate(rows[:limit], 1):
        if not isinstance(row, dict) or not (url := _optional_text(row.get('url'))):
            invalid = True
            continue
        score = row.get('score')
        published = _optional_text(row.get('published_date'))
        hits.append(SearchHit(
            url=url, title=_optional_text(row.get('title')), snippet=_optional_text(row.get('content')),
            published_date=published, language=_optional_text(row.get('language')),
            provider_score=float(score) if type(score) in (int, float) and 0 <= score <= 1 else None,
            result_id=_optional_text(row.get('id')), provider_rank=rank,
            warnings=('provider_date_may_be_last_updated',) if published else (),
        ))
    if invalid and not hits:
        raise SearchError('malformed_response')
    return SearchResponse(tuple(hits), _optional_text(payload.get('request_id')),
                          ('malformed_hits_skipped',) if invalid else ())


class TavilySearchProvider:
    """POST directly to Tavily over HTTPS. Returned URLs are never fetched."""

    name = 'tavily'

    def __init__(self, config: Settings = settings):
        secret = config.tavily_api_key
        self._key = secret.get_secret_value().strip() if secret else ''
        self._timeout = config.tavily_timeout_seconds

    def search(self, query: SearchQuery, *, limit: int) -> SearchResponse:
        if not re.fullmatch(r'[A-Za-z0-9_-]+', self._key):
            raise SearchError('not_configured')
        limit = max(1, min(limit, 20))
        body = json.dumps({
            'query': query.text, 'search_depth': 'basic', 'max_results': limit,
            'include_published_date': True, 'include_answer': False, 'include_raw_content': False,
            'auto_parameters': False,
        }).encode('utf-8')
        connection = http.client.HTTPSConnection('api.tavily.com', timeout=self._timeout)
        try:
            connection.request('POST', '/search', body=body, headers={
                'Authorization': f'Bearer {self._key}', 'Content-Type': 'application/json',
            })
            response = connection.getresponse()
            if response.status in {401, 403}:
                raise SearchError('authentication_error')
            if response.status in {429, 432, 433}:
                raise SearchError('rate_limited')
            if response.status != 200:
                raise SearchError('provider_error')
            data = response.read(_MAX_BODY + 1)
            if len(data) > _MAX_BODY:
                raise SearchError('malformed_response')
            return _parse_response(data, limit)
        except TimeoutError:
            raise SearchError('timeout') from None
        except http.client.IncompleteRead:
            raise SearchError('malformed_response') from None
        except (OSError, http.client.HTTPException):
            raise SearchError('network_error') from None
        finally:
            connection.close()
