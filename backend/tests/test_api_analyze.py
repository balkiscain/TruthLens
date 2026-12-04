"""Step 10 HTTP integration tests for /api/analyze with fake, offline providers.

No live Tavily or GLM calls and no internet access. The route runs the real
Step 9 pipeline; only the search and explanation providers are replaced.
"""

from __future__ import annotations

import http.client
import json

import pytest
from fastapi.testclient import TestClient

import app.api.routes as routes
from app.api.routes import ANALYSIS_FAILED_DETAIL, get_pipeline
from app.config import settings
from app.main import app
from app.schemas.analysis_schema import AnalysisResponse
from app.services.analysis_pipeline import AnalysisPipeline, build_default_pipeline
from app.services.evidence_analysis import EvidenceAnalyzer
from app.services.evidence_retrieval import EvidenceRetriever
from app.services.explanation_provider import ExplanationProviderError
from app.services.explanations import ExplanationService
from app.services.search_provider import SearchError, SearchHit, SearchResponse
from app.services.text_preprocessor import preprocess_text

CLAIM_TEXT = ('Scientists discovered a new battery technology in 2025. '
              'It can charge a phone in five seconds.')
HIT = SearchHit(
    url='https://example.org/battery?utm_source=x#top',
    title='Scientists discover new battery technology',
    snippet='Scientists discovered a new battery technology in 2025 that can charge a phone in five seconds.',
    published_date='2025-03-01',
    language='en',
)
client = TestClient(app)


class FakeSearch:
    name = 'fake'

    def __init__(self, *, hits=(HIT,), error: str | None = None):
        self.hits = tuple(hits)
        self.error = error

    def search(self, query, *, limit):
        if self.error is not None:
            raise SearchError(self.error)
        return SearchResponse(self.hits)


class FlakySearch:
    """Fails every second call so one claim gets a mix of successful and failed searches."""

    name = 'fake'

    def __init__(self):
        self.calls = 0

    def search(self, query, *, limit):
        self.calls += 1
        if self.calls % 2 == 0:
            raise SearchError('provider_error')
        return SearchResponse((HIT,))


class FakeLlm:
    def __init__(self, code: str):
        self.code = code
        self.name = 'fake-llm'

    def complete(self, messages, *, max_tokens):
        raise ExplanationProviderError(self.code)


class SpyPipeline:
    """Records endpoint-to-pipeline calls and delegates to the wrapped pipeline's own run()."""

    def __init__(self, inner):
        self.inner = inner
        self.calls: list[tuple[str, str]] = []

    def run(self, text, *, language='en'):
        self.calls.append((text, language))
        return self.inner.run(text, language=language)


def _pipeline(search=None, llm=None) -> AnalysisPipeline:
    return AnalysisPipeline(
        retriever=EvidenceRetriever(search or FakeSearch()),
        analyzer=EvidenceAnalyzer(),
        explainer=ExplanationService(llm),
    )


@pytest.fixture
def serve():
    """Route /api/analyze through the given pipeline for one test."""
    def _serve(pipeline: AnalysisPipeline) -> SpyPipeline:
        spy = SpyPipeline(pipeline)
        app.dependency_overrides[get_pipeline] = lambda: spy
        return spy
    yield _serve
    app.dependency_overrides.pop(get_pipeline, None)


def _post(text: str, **extra):
    return client.post('/api/analyze', json={'text': text, **extra})


def test_successful_analysis_returns_multiple_claims_with_traceable_ids(serve):
    spy = serve(_pipeline())
    response = _post(CLAIM_TEXT)

    assert response.status_code == 200
    body = response.json()
    assert spy.calls == [(CLAIM_TEXT, 'en')]  # the endpoint really invoked the pipeline
    assert len(body['claims']) >= 2
    claim_ids = [item['claim']['claim_id'] for item in body['claims']]
    assert len(claim_ids) == len(set(claim_ids))

    evidence_ids = {ev['evidence_id'] for item in body['claims'] for ev in item['evidence']}
    assert evidence_ids, 'fake search should yield candidates'
    for item in body['claims']:
        assert item['score']['category']
        assert -100 <= item['score']['strength_score'] <= 100
        for ref in item['explanation']['references']:
            assert ref['evidence_id'] in evidence_ids
    assert all(ev['original_url'] == HIT.url for item in body['claims'] for ev in item['evidence'])
    assert 'not' in body['disclaimer'] and 'verdict' in body['disclaimer']


def test_offsets_index_normalized_text_and_source_sentence_is_preserved(serve):
    serve(_pipeline())
    body = _post(CLAIM_TEXT).json()
    normalized = preprocess_text(CLAIM_TEXT).normalized_text

    for item in body['claims']:
        claim = item['claim']
        assert normalized[claim['char_start']:claim['char_end']] == claim['text']
        assert claim['source_sentence']
        assert claim['text'] in claim['source_sentence'] or claim['source_sentence'] in normalized


def test_response_validates_against_schema_and_is_json_serializable(serve):
    serve(_pipeline())
    response = _post(CLAIM_TEXT)
    json.dumps(response.json())  # raises if anything is not JSON-native
    AnalysisResponse.model_validate(response.json())  # schema round-trip


def test_output_language_is_selectable_independently_of_claim_language(serve):
    spy = serve(_pipeline())
    body = _post(CLAIM_TEXT, language='fr').json()

    assert spy.calls[-1] == (CLAIM_TEXT, 'fr')
    assert body['language'] == 'fr'
    assert all(item['explanation']['output_language'] == 'fr' for item in body['claims'] if item['explanation'])


@pytest.mark.parametrize('text', ['', '   ', '\n\t  '])
def test_empty_and_whitespace_input_is_rejected_before_pipeline(serve, text):
    spy = serve(_pipeline())
    assert _post(text).status_code == 422
    assert spy.calls == []


def test_oversized_input_is_rejected_before_pipeline(serve, monkeypatch):
    monkeypatch.setattr(settings, 'max_text_length', 50)
    spy = serve(_pipeline())
    response = _post('a' * 51)
    assert response.status_code == 422
    assert 'maximum allowed length' in response.text
    assert spy.calls == []


def test_unsupported_output_language_is_rejected(serve):
    spy = serve(_pipeline())
    assert _post(CLAIM_TEXT, language='de').status_code == 422
    assert spy.calls == []


def test_missing_api_keys_run_offline_with_explicit_warnings(monkeypatch):
    """Real get_pipeline path with no keys: no network call is attempted."""
    def no_network(*args, **kwargs):
        raise AssertionError('network must not be used without API keys')

    monkeypatch.setattr(http.client, 'HTTPSConnection', no_network)
    monkeypatch.setattr(settings, 'tavily_api_key', None)
    monkeypatch.setattr(settings, 'glm_api_key', None)
    app.dependency_overrides.pop(get_pipeline, None)

    response = _post(CLAIM_TEXT)
    body = response.json()

    assert response.status_code == 200
    assert body['status'] == 'degraded'
    assert 'search_not_configured' in body['warnings']
    assert body['claims'] and all(item['explanation']['source'] == 'template' for item in body['claims'])


def test_search_provider_failure_is_a_safe_degraded_response(serve):
    serve(_pipeline(FakeSearch(error='provider_error')))
    response = _post(CLAIM_TEXT)
    body = response.json()

    assert response.status_code == 200
    assert body['status'] == 'degraded'
    assert 'search_provider_error' in body['warnings']
    assert all(item['score'] is not None for item in body['claims'])


def test_partial_retrieval_is_reported_per_claim(serve):
    serve(_pipeline(FlakySearch()))
    body = _post(CLAIM_TEXT).json()

    assert body['status'] == 'degraded'
    assert 'search_provider_error' in body['warnings']
    assert any(item['retrieval_status'] == 'partial' for item in body['claims'])


def test_explanation_llm_failure_falls_back_to_templates(serve):
    serve(_pipeline(llm=FakeLlm('timeout')))
    body = _post(CLAIM_TEXT).json()

    # Template fallback is surfaced per claim; the pipeline keeps the explain stage 'ok' (Step 9 design).
    assert body['claims']
    for item in body['claims']:
        assert item['explanation']['source'] == 'template'
        assert 'llm_timeout' in item['explanation']['warnings']
        assert item['explanation']['summary']


def test_unsupported_claim_language_is_not_searched(serve):
    search = FakeSearch()
    serve(_pipeline(search))
    body = _post('Ein neues Batterie-System wurde 2025 entwickelt.').json()

    assert body['status'] in {'ok', 'degraded'}
    assert all(item['retrieval_status'] in {None, 'unsupported_language', 'no_query'}
               for item in body['claims'])


def test_unexpected_internal_error_returns_generic_500_without_leaking(serve):
    secret = 'INTERNAL-SECRET-XYZ'

    class Broken(AnalysisPipeline):
        def run(self, text, *, language='en'):
            raise RuntimeError(secret)

    serve(Broken(retriever=EvidenceRetriever(FakeSearch()), analyzer=EvidenceAnalyzer(),
                 explainer=ExplanationService()))
    response = client.post('/api/analyze', json={'text': CLAIM_TEXT})

    assert response.status_code == 500
    assert response.json() == {'detail': ANALYSIS_FAILED_DETAIL}
    assert secret not in response.text and 'Traceback' not in response.text


def test_response_mapper_failure_returns_generic_500(serve, monkeypatch):
    serve(_pipeline())

    def broken_mapper(result):
        raise ValueError('mapper internals')

    monkeypatch.setattr(routes, 'build_analysis_response', broken_mapper)
    response = _post(CLAIM_TEXT)

    assert response.status_code == 500
    assert 'mapper internals' not in response.text


def test_default_pipeline_is_constructed_from_settings():
    """Guards the production dependency: it builds a pipeline without touching the network."""
    app.dependency_overrides.pop(get_pipeline, None)
    pipeline = get_pipeline()
    assert isinstance(pipeline, AnalysisPipeline)
    assert isinstance(build_default_pipeline(settings), AnalysisPipeline)
