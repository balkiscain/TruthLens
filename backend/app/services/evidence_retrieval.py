"""Step 5: gather and rank candidates, without deciding truth or fetching source URLs."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from datetime import date, datetime, timezone
from email.utils import parsedate_to_datetime
from hashlib import sha256
from typing import Literal, get_args
from urllib.parse import unquote_plus, urlsplit, urlunsplit

from app.services.claim_language import arabic_match_text
from app.services.entity_context import ClaimContext, ContextResult
from app.services.evidence_queries import ENTITY_KINDS, QUERY_LANGUAGES, SearchQuery, generate_queries
from app.services.search_provider import SearchError, SearchFailure, SearchHit, SearchProvider


@dataclass(frozen=True)
class Relevance:
    """Lexical retrieval signals only. Missing or different dates carry no penalty."""

    claim_terms_matched: tuple[str, ...]
    claim_term_count: int
    query_terms_matched: tuple[str, ...]
    query_term_count: int
    entities_matched: tuple[str, ...]
    entity_count: int
    publication_year_matches: bool | None

    @property
    def score(self) -> float:
        return (0.40 * len(self.claim_terms_matched) / max(1, self.claim_term_count)
                + 0.30 * len(self.query_terms_matched) / max(1, self.query_term_count)
                + 0.25 * len(self.entities_matched) / max(1, self.entity_count)
                + 0.05 * bool(self.publication_year_matches))


@dataclass(frozen=True)
class EvidenceObservation:
    query: SearchQuery
    provider: str
    retrieved_at: datetime
    provider_rank: int
    request_id: str | None
    hit: SearchHit  # unmodified provider fields, including the original URL and date string
    relevance: Relevance


@dataclass(frozen=True)
class EvidenceCandidate:
    evidence_id: str
    claim_id: str
    canonical_url: str
    domain: str
    primary: EvidenceObservation
    observations: tuple[EvidenceObservation, ...]
    publication_date: date | None
    warnings: tuple[str, ...]
    publication_date_source: EvidenceObservation | None = None


AttemptStatus = SearchFailure | Literal['ok', 'empty', 'budget_exhausted']
ClaimStatus = Literal['ok', 'empty', 'partial', 'unavailable', 'failed', 'not_searched',
                      'unsupported_language', 'no_query']


@dataclass(frozen=True)
class SearchAttempt:
    query: SearchQuery
    status: AttemptStatus
    performed: bool
    request_id: str | None = None
    warnings: tuple[str, ...] = ()


@dataclass(frozen=True)
class ClaimEvidence:
    context: ClaimContext
    status: ClaimStatus
    attempts: tuple[SearchAttempt, ...] = ()
    candidates: tuple[EvidenceCandidate, ...] = ()


@dataclass(frozen=True)
class EvidenceResult:
    context: ContextResult  # retains Step 3 skips, including unsupported/mixed language tags
    provider: str
    claims: tuple[ClaimEvidence, ...]
    searches_attempted: int


_TRACKING_KEYS = {'fbclid', 'gclid', 'msclkid'}
_STOP_WORDS = frozenset(('a an the of to in at by on for was were is are and or with from '
                        'le la les du des de un une en dans sur pour avec au aux est ont et '
                        'في من الي عن علي و هو هي').split())
_WORD = re.compile(r'[^\W_]+')
_SAFE_FAILURES = frozenset(get_args(SearchFailure))
_HALT = frozenset({'not_configured', 'authentication_error', 'rate_limited'})


def _canonicalize(raw: str) -> tuple[str, str] | None:
    # Validate the page URL, not the fragment; the original hit stays untouched.
    url = raw.strip().partition('#')[0]
    if any(ch.isspace() or ord(ch) < 32 or ch in '\\<>"' for ch in url):
        return None
    try:
        parts = urlsplit(url)
        host = parts.hostname
        if (parts.scheme not in {'http', 'https'} or not host or parts.username is not None
                or '%' in host):
            return None
        port = parts.port
        host = host.encode('idna').decode('ascii').lower()
    except (ValueError, UnicodeError):
        return None
    netloc = f'[{host}]' if ':' in host else host
    default = 443 if parts.scheme == 'https' else 80
    if port is not None and port != default:
        netloc += f':{port}'
    # Do not reorder/encode arbitrary query params or fold path case.
    fields = parts.query.split('&') if parts.query else []
    kept = []
    for field in fields:
        key = unquote_plus(field.partition('=')[0]).lower()
        if not key.startswith('utm_') and key not in _TRACKING_KEYS:
            kept.append(field)
    return urlunsplit((parts.scheme, netloc, parts.path or '/', '&'.join(kept), '')), host


def _publication_date(raw: str | None) -> date | None:
    if not raw:
        return None
    try:
        return date.fromisoformat(raw.strip())
    except ValueError:
        pass
    try:
        return datetime.fromisoformat(raw.strip()).date()
    except ValueError:
        pass
    try:
        return parsedate_to_datetime(raw).date()
    except (ValueError, TypeError, OverflowError):
        return None


def _words(text: str) -> tuple[str, ...]:
    text = arabic_match_text(unicodedata.normalize('NFC', text).casefold())
    return tuple(_WORD.findall(''.join(str(unicodedata.decimal(ch)) if ch.isdecimal() else ch for ch in text)))


def _terms(text: str) -> set[str]:
    return set(_words(text)) - _STOP_WORDS


class _Ranker:
    def __init__(self, context: ClaimContext):
        self.terms = _terms(context.claim.text)
        self.entities = {_words(item.span.text): item.span.text for item in context.annotations
                         if item.kind in ENTITY_KINDS and _words(item.span.text)}
        self.years = {int(year) for item in context.annotations
                      if item.value and item.kind in {'date', 'year', 'time_period'}
                      for year in re.findall(r'\b[0-9]{4}\b', item.value)}

    def rank(self, hit: SearchHit, query_terms: set[str], published: date | None) -> Relevance:
        title = _words(hit.title or '')
        snippet = _words(hit.snippet or '')
        haystack = (' ' + ' '.join(title) + ' ', ' ' + ' '.join(snippet) + ' ')
        entities = tuple(text for words, text in self.entities.items()
                         if any(f" {' '.join(words)} " in field for field in haystack))
        terms = set(title) | set(snippet)
        return Relevance(tuple(sorted(self.terms & terms)), len(self.terms),
                         tuple(sorted(query_terms & terms)), len(query_terms), entities, len(self.entities),
                         published.year in self.years if published and self.years else None)


def _candidate(claim_id: str, url: str, domain: str,
               observations: list[EvidenceObservation]) -> EvidenceCandidate:
    primary = max(observations, key=lambda item: item.relevance.score)
    hit = primary.hit
    raw_dates = {obs.hit.published_date for obs in observations if obs.hit.published_date}
    parsed_dates = {raw: _publication_date(raw) for raw in raw_dates}
    dated = [obs for obs in observations if parsed_dates.get(obs.hit.published_date)]
    date_source = max(dated, key=lambda item: item.relevance.score, default=None)
    published = parsed_dates[date_source.hit.published_date] if date_source else None

    warnings = list(hit.warnings)
    for field in ('title', 'snippet', 'language'):
        if not getattr(hit, field):
            warnings.append(f'missing_{field}')
    if date_source is not None and date_source is not primary:
        warnings.extend(date_source.hit.warnings)
    if not raw_dates:
        warnings.append('missing_published_date')
    if None in parsed_dates.values():
        warnings.append('unrecognized_published_date')
    if len(raw_dates) > 1:
        warnings.append('multiple_provider_date_values')
    if len(set(parsed_dates.values()) - {None}) > 1:
        warnings.append('conflicting_publication_dates')
    evidence_id = sha256(f'{claim_id}\0{url}'.encode('utf-8', errors='surrogatepass')).hexdigest()
    return EvidenceCandidate(evidence_id, claim_id, url, domain, primary, tuple(observations),
                             published, tuple(dict.fromkeys(warnings)), publication_date_source=date_source)


def _status(attempts: list[SearchAttempt]) -> ClaimStatus:
    statuses = {item.status for item in attempts}
    successes = statuses & {'ok', 'empty'}
    if successes:
        if statuses - {'ok', 'empty'} or any(item.warnings for item in attempts):
            return 'partial'
        return 'ok' if 'ok' in statuses else 'empty'
    if statuses & _HALT:
        return 'unavailable'
    return 'not_searched' if statuses == {'budget_exhausted'} else 'failed'


class EvidenceRetriever:
    """Serial searches, no retries. Operational failures are isolated by query."""

    def __init__(self, provider: SearchProvider, *, max_requests: int = 12, results_per_query: int = 5):
        if not 1 <= max_requests <= 24 or not 1 <= results_per_query <= 20:
            raise ValueError('max_requests must be 1–24 and results_per_query 1–20')
        self.provider = provider
        self.max_requests = max_requests
        self.results_per_query = results_per_query

    def retrieve(self, document: ContextResult) -> EvidenceResult:
        remaining = self.max_requests
        halted: SearchFailure | None = None
        output = []
        provider = self.provider.name
        for context in document.claims:
            if context.claim.language not in QUERY_LANGUAGES:
                output.append(ClaimEvidence(context, 'unsupported_language'))
                continue
            queries = generate_queries(context)
            if not queries:
                output.append(ClaimEvidence(context, 'no_query'))
                continue
            groups: dict[tuple[str, str], list[EvidenceObservation]] = {}
            ranker = _Ranker(context)
            attempts = []
            for query in queries:
                if halted or not remaining:
                    attempts.append(SearchAttempt(query, halted or 'budget_exhausted', False))
                    continue
                remaining -= 1
                try:
                    response = self.provider.search(query, limit=self.results_per_query)
                except SearchError as error:
                    code = error.code
                    if type(code) is not str or code not in _SAFE_FAILURES:
                        code = 'provider_error'
                    attempts.append(SearchAttempt(query, code, True))
                    if code in _HALT:
                        halted = code
                    continue
                except Exception:
                    # Provider exceptions may contain secrets; never copy or log them.
                    attempts.append(SearchAttempt(query, 'provider_error', True))
                    continue
                retrieved_at = datetime.now(timezone.utc)
                query_terms = _terms(query.text)
                accepted = invalid = 0
                for position, hit in enumerate(response.hits[:self.results_per_query], 1):
                    canonical = _canonicalize(hit.url)
                    if canonical is None:
                        invalid += 1
                        continue
                    relevance = ranker.rank(hit, query_terms, _publication_date(hit.published_date))
                    groups.setdefault(canonical, []).append(EvidenceObservation(
                        query, provider, retrieved_at, hit.provider_rank or position, response.request_id, hit, relevance,
                    ))
                    accepted += 1
                outcome: AttemptStatus = 'ok' if accepted else 'malformed_response' if invalid else 'empty'
                warnings = response.warnings + (('invalid_urls_skipped',) if invalid else ())
                attempts.append(SearchAttempt(query, outcome, True, response.request_id, warnings))
            candidates = [_candidate(context.claim.claim_id, url, domain, hits)
                          for (url, domain), hits in groups.items()]
            candidates.sort(key=lambda item: (-item.primary.relevance.score, item.canonical_url))
            output.append(ClaimEvidence(context, _status(attempts), tuple(attempts), tuple(candidates)))
        return EvidenceResult(document, provider, tuple(output), self.max_requests - remaining)
