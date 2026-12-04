"""Step 5 regressions. All provider responses and network failures are synthetic."""

import json
from dataclasses import replace
from datetime import date, timezone

import pytest

from app.config import Settings
from app.services.claim_extractor import Claim, extract_claims
from app.services.entity_context import ClaimContext, enrich_claim, enrich_claims
from app.services.evidence_queries import MAX_QUERY_LENGTH, generate_queries
from app.services.evidence_retrieval import EvidenceRetriever
from app.services.search_provider import SearchError, SearchHit, SearchResponse, TavilySearchProvider
from app.services.text_preprocessor import preprocess_text


class FakeProvider:
    name = 'fake'

    def __init__(self, *responses):
        self.responses = iter(responses)
        self.calls = []

    def search(self, query, *, limit):
        self.calls.append((query, limit))
        response = next(self.responses)
        if isinstance(response, Exception):
            raise response
        return response


def document(raw='The lab at MIT recorded 100 tests in Paris in 2025.'):
    return enrich_claims(extract_claims(preprocess_text(raw)))


def direct_claim(text, language):
    return Claim('fixture', text, text, 5, 5 + len(text), language, 'factual', 0.8)


@pytest.mark.parametrize(('language', 'text', 'anchors'), [
    ('en', 'MIT recorded 100 tests in Paris in 2025.', ('MIT', '100', 'Paris', '2025')),
    ('fr', 'Le CNRS a publié un rapport à Paris le 5 mars 2025.', ('CNRS', 'rapport', 'Paris', '5 mars 2025')),
    ('ar', 'سَجَّلَتْ جَامِعَةُ القَاهِرَةِ ١٠٠ اختبار في ٢٠٢٥۔', ('جَامِعَةُ القَاهِرَةِ', '١٠٠', '٢٠٢٥')),
    ('mixed', 'MIT recorded a mass of 3.5 kg; بلغت المبيعات ١٢٫٥٪ في ٢٠٢٥۔', ('MIT', '3.5 kg', '١٢٫٥٪', '٢٠٢٥')),
])
def test_tc1_queries_use_original_words_and_context(language, text, anchors):
    claim = direct_claim(text, language)
    full, focused = generate_queries(enrich_claim(claim))
    assert claim.text == text
    assert full.text == text.rstrip('.۔')
    assert full.language == focused.language == language
    assert full.strategy == 'claim_text' and focused.strategy == 'context_spans'
    assert all(anchor in focused.text for anchor in anchors)
    assert full.text != focused.text


def test_tc1_fallback_dedup_and_length():
    no_context = ClaimContext(direct_claim('Water freezes.', 'en'))
    assert [q.text for q in generate_queries(no_context)] == ['Water freezes']
    redundant = enrich_claim(direct_claim('MIT recorded tests.', 'en'))
    assert len(generate_queries(redundant)) == 1
    long = ClaimContext(direct_claim('La batterie ' * 100, 'fr'))
    assert 0 < len(generate_queries(long)[0].text) <= MAX_QUERY_LENGTH


def test_tc1_unsupported_empty_and_document_skips():
    original = document('Das Wasser ist kalt.')
    unsupported = enrich_claim(direct_claim('Das Wasser ist kalt.', 'de'))
    blank = ClaimContext(direct_claim(' … ', 'en'))
    provider = FakeProvider()
    result = EvidenceRetriever(provider).retrieve(replace(original, claims=(unsupported, blank)))
    assert [claim.status for claim in result.claims] == ['unsupported_language', 'no_query']
    assert result.context.extraction.skipped[0].reason == 'unsupported_language'
    assert not provider.calls


def test_tc2_mixed_document_continues_after_timeout():
    mixed = document('MIT recorded a mass of 3.5 kg in 2025. '
                     'Les ventes du CNRS ont augmenté. بلغت المبيعات ١٢٫٥٪ في ٢٠٢٦.')
    queries = [q for claim in mixed.claims for q in generate_queries(claim)]
    assert {q.language for q in queries} == {'en', 'fr', 'ar'}
    provider = FakeProvider(SearchError('timeout'), *(SearchResponse(()) for _ in queries[1:]))
    result = EvidenceRetriever(provider).retrieve(mixed)
    assert result.context is mixed
    assert result.claims[0].attempts[0].status == 'timeout'
    assert result.claims[-1].status == 'empty'
    assert [q for q, _ in provider.calls] == queries


def test_tc2_partial_budget_and_empty_are_distinct():
    original = document('MIT recorded 100 tests in Paris in 2025. Les ventes du CNRS ont augmenté.')
    provider = FakeProvider(SearchResponse((SearchHit('https://example.org/x'),)))
    result = EvidenceRetriever(provider, max_requests=1, results_per_query=1).retrieve(original)
    assert result.searches_attempted == 1
    first, second = result.claims
    assert (first.status, second.status) == ('partial', 'not_searched')
    assert [item.status for item in first.attempts] == ['ok', 'budget_exhausted']
    assert first.candidates and not second.candidates
    assert provider.calls[0][1] == 1
    empty = FakeProvider(SearchResponse(()), SearchResponse(()))
    assert EvidenceRetriever(empty).retrieve(document()).claims[0].status == 'empty'


@pytest.mark.parametrize('code', ['rate_limited', 'authentication_error'])
def test_tc2_halts_unavailable_provider_but_preserves_success(code):
    original = document('MIT recorded 100 tests in Paris in 2025. Les ventes du CNRS ont augmenté.')
    provider = FakeProvider(SearchResponse((SearchHit('https://example.org/x'),)), SearchError(code))
    result = EvidenceRetriever(provider).retrieve(original)
    first, second = result.claims
    assert first.status == 'partial' and first.candidates
    assert second.status == 'unavailable' and not second.candidates
    assert all(attempt.status == code and not attempt.performed for attempt in second.attempts)
    assert result.searches_attempted == 2


@pytest.fixture
def http_stub(monkeypatch):
    def install(status=200, body=b'{"results": []}', error=None):
        calls = []

        class Connection:
            def __init__(self, host, *, timeout):
                calls.append(('connect', host, timeout))

            def request(self, method, path, **kwargs):
                calls.append(('request', method, path, kwargs))
                if error:
                    raise error

            def getresponse(self):
                class Response:
                    def read(self, limit):
                        return body[:limit]
                response = Response()
                response.status = status
                return response

            def close(self):
                calls.append(('closed',))

        monkeypatch.setattr('app.services.search_provider.http.client.HTTPSConnection', Connection)
        return calls
    return install


def test_tc2_credentials_absent_never_open_http(monkeypatch, http_stub):
    monkeypatch.delenv('TAVILY_API_KEY', raising=False)
    calls = http_stub()
    result = EvidenceRetriever(TavilySearchProvider(Settings(_env_file=None))).retrieve(document())
    claim, = result.claims
    assert claim.status == 'unavailable'
    assert {attempt.status for attempt in claim.attempts} == {'not_configured'}
    assert not calls and not claim.candidates


@pytest.mark.parametrize(('status', 'body', 'error', 'code'), [
    (401, b'', None, 'authentication_error'),
    (429, b'', None, 'rate_limited'),
    (432, b'', None, 'rate_limited'),
    (500, b'', None, 'provider_error'),
    (302, b'', None, 'provider_error'),
    (200, b'', TimeoutError('hidden'), 'timeout'),
    (200, b'', OSError('hidden'), 'network_error'),
    (200, b'{', None, 'malformed_response'),
    (200, b'{"results": {}}', None, 'malformed_response'),
    (200, b'{"results": [null]}', None, 'malformed_response'),
    (200, b' ' * (512 * 1024 + 1), None, 'malformed_response'),
])
def test_tc2_maps_tavily_failures(status, body, error, code, http_stub):
    calls = http_stub(status, body, error)
    provider = TavilySearchProvider(Settings(_env_file=None, tavily_api_key='fixture-key'))
    with pytest.raises(SearchError, match=f'^{code}$'):
        provider.search(generate_queries(document().claims[0])[0], limit=5)
    assert calls[-1] == ('closed',)


def test_tc2_tavily_wire_contract_and_metadata(monkeypatch, http_stub):
    monkeypatch.setenv('TAVILY_API_KEY', 'fixture-key')
    monkeypatch.setenv('TAVILY_TIMEOUT_SECONDS', '2.5')
    body = json.dumps({'request_id': 'r-1', 'results': [None, {
        'id': 'row-2', 'url': 'https://example.org/report', 'title': 'Résultats',
        'content': 'Rapport', 'published_date': 'Tue, 11 Mar 2025 17:00:00 GMT', 'score': 0.67,
    }]}).encode()
    calls = http_stub(body=body)
    config = Settings(_env_file=None)
    assert 'fixture-key' not in repr(config)
    query = generate_queries(enrich_claim(direct_claim('بلغت المبيعات ١٢٪.', 'ar')))[0]
    response = TavilySearchProvider(config).search(query, limit=5)
    hit, = response.hits
    assert calls[0] == ('connect', 'api.tavily.com', 2.5)
    _, method, path, request = calls[1]
    assert (method, path) == ('POST', '/search')
    assert request['headers']['Authorization'] == 'Bearer fixture-key'
    payload = json.loads(request['body'])
    assert payload['query'] == query.text and payload['max_results'] == 5
    assert payload['include_published_date'] and not payload['include_answer']
    assert response.request_id == 'r-1' and response.warnings == ('malformed_hits_skipped',)
    assert (hit.result_id, hit.provider_rank, hit.provider_score) == ('row-2', 2, 0.67)
    assert hit.title == 'Résultats' and hit.language is None
    assert 'provider_date_may_be_last_updated' in hit.warnings


def test_tc3_url_dedup_preserves_observations_and_unknown_dates():
    raw = 'https://EXAMPLE.org:443/report?edition=2&utm_source=feed#paragraph'
    canonical = 'https://example.org/report?edition=2'
    first = SearchHit(raw, 'MIT', 'Résultats', language='fr', provider_score=0.31)
    second = SearchHit(canonical, 'MIT recorded 100 tests in Paris', 'Full report', '2025-03-11')
    unknown = SearchHit('https://example.org/report?edition=3')
    bad = SearchHit('javascript:alert(1)')
    responses = (SearchResponse((first, unknown, bad), 'r1'), SearchResponse((second,), 'r2'))
    result = EvidenceRetriever(FakeProvider(*responses)).retrieve(document()).claims[0]
    assert result.status == 'partial' and 'invalid_urls_skipped' in result.attempts[0].warnings
    merged, missing = result.candidates
    assert merged.canonical_url == canonical and merged.domain == 'example.org'
    assert merged.claim_id == result.context.claim.claim_id
    assert merged.primary.hit == second and merged.publication_date == date(2025, 3, 11)
    assert [obs.hit for obs in merged.observations] == [first, second]
    assert [obs.request_id for obs in merged.observations] == ['r1', 'r2']
    assert [obs.query.strategy for obs in merged.observations] == ['claim_text', 'context_spans']
    assert all(obs.provider == 'fake' and obs.retrieved_at.tzinfo == timezone.utc for obs in merged.observations)
    assert missing.publication_date is None and 'missing_published_date' in missing.warnings
    again = EvidenceRetriever(FakeProvider(*responses)).retrieve(document()).claims[0]
    assert again.candidates[0].evidence_id == merged.evidence_id


def test_tc4_ranking_explains_overlap_and_keeps_contradictory_snippets():
    unrelated = SearchHit('https://example.gov/home', 'Local weather', provider_score=1.0)
    contradiction = SearchHit('https://example.org/a', 'MIT recorded 90 tests in Paris, not 100',
                              published_date='Tue, 11 Mar 2025 17:00:00 GMT', provider_score=0.2)
    result = EvidenceRetriever(FakeProvider(SearchResponse((unrelated, contradiction)), SearchResponse(()))).retrieve(document())
    match, weak = result.claims[0].candidates
    assert match.primary.hit == contradiction and weak.primary.hit == unrelated
    assert match.publication_date == date(2025, 3, 11)
    signals = match.primary.relevance
    assert signals.publication_year_matches is True
    assert signals.entities_matched == ('MIT', 'Paris')
    assert {'mit', 'recorded', 'tests'} <= set(signals.claim_terms_matched)
    assert signals.query_terms_matched and signals.score > weak.primary.relevance.score


def test_tc4_arabic_matches_diacritics_and_digit_variants_without_rewriting():
    enriched = enrich_claim(direct_claim('سَجَّلَتْ جَامِعَةُ القَاهِرَةِ ١٠٠ اختبار في ٢٠٢٥۔', 'ar'))
    source = SearchHit('https://example.org/ar', snippet='سجلت جامعة القاهرة 100 اختبار', published_date='not a date')
    original = replace(document(), claims=(enriched,))
    provider = FakeProvider(SearchResponse((source,)), SearchResponse(()))
    candidate, = EvidenceRetriever(provider).retrieve(original).claims[0].candidates
    assert candidate.primary.hit == source
    assert '100' in candidate.primary.relevance.claim_terms_matched
    assert candidate.primary.relevance.entities_matched == ('جَامِعَةُ القَاهِرَةِ',)
    assert candidate.publication_date is None and 'unrecognized_published_date' in candidate.warnings


@pytest.mark.parametrize('error_type', [RuntimeError, SearchError])
def test_tc5_unexpected_provider_failure_is_safe_and_local(error_type, caplog, capsys):
    private = 'Bearer fixture-secret; body=fixture-response'
    original = document('MIT recorded 100 tests in Paris in 2025. Les ventes du CNRS ont augmenté.')
    queries = [q for claim in original.claims for q in generate_queries(claim)]
    hit = SearchHit('https://example.org/report')
    provider = FakeProvider(error_type(private), *(SearchResponse((hit,)) for _ in queries[1:]))

    result = EvidenceRetriever(provider).retrieve(original)

    first, second = result.claims
    assert [attempt.status for attempt in first.attempts] == ['provider_error', 'ok']
    failed = first.attempts[0]
    assert failed.performed and failed.request_id is None and not failed.warnings
    assert first.status == 'partial' and first.candidates
    assert second.status == 'ok' and second.candidates
    assert result.searches_attempted == len(queries)
    assert [q for q, _ in provider.calls] == queries
    output = capsys.readouterr()
    for sensitive in ('fixture-secret', 'fixture-response'):
        assert sensitive not in repr(result) + caplog.text + output.out + output.err


def test_tc6_fragments_do_not_affect_deduplication():
    page = 'https://example.org/report'
    urls = (page + '#paragraph one', page + '#paragraph-two', page + '%23paragraph-one')
    hits = tuple(SearchHit(url) for url in urls)
    provider = FakeProvider(SearchResponse((hits[0],)), SearchResponse(hits[1:]))

    claim, = EvidenceRetriever(provider).retrieve(document()).claims

    assert claim.status == 'ok'
    by_url = {candidate.canonical_url: candidate for candidate in claim.candidates}
    assert set(by_url) == {page, urls[2]}
    assert tuple(obs.hit.url for obs in by_url[page].observations) == urls[:2]


@pytest.mark.parametrize(('primary_date', 'third_date', 'source_index', 'conflict'), [
    (None, '2024-02-10', 1, True),
    ('not a date', 'Tue, 11 Mar 2025 17:00:00 GMT', 1, False),
    ('2025-03-11', '2024-02-10', 0, True),
])
def test_tc7_date_aggregation_preserves_rank_and_provenance(primary_date, third_date, source_index, conflict):
    url = 'https://example.org/report'
    caveat = 'provider_date_may_be_last_updated'
    primary = SearchHit(url, 'MIT recorded 100 tests in Paris', published_date=primary_date)
    dated = SearchHit(url, 'MIT', published_date='2025-03-11', warnings=(caveat,))
    other = SearchHit(url, 'Weather forecast', published_date=third_date)
    provider = FakeProvider(SearchResponse((primary,), 'r1'), SearchResponse((dated, other), 'r2'))

    candidate, = EvidenceRetriever(provider).retrieve(document()).claims[0].candidates

    assert candidate.primary.hit is primary
    assert tuple(obs.hit for obs in candidate.observations) == (primary, dated, other)
    assert candidate.publication_date == date(2025, 3, 11)
    assert candidate.publication_date_source is candidate.observations[source_index]
    assert 'missing_published_date' not in candidate.warnings
    assert 'multiple_provider_date_values' in candidate.warnings
    assert ('conflicting_publication_dates' in candidate.warnings) == conflict
    if source_index == 1:
        assert candidate.publication_date_source.request_id == 'r2'
        assert caveat in candidate.warnings
    if primary_date == 'not a date':
        assert 'unrecognized_published_date' in candidate.warnings
