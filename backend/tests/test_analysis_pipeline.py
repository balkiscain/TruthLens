"""Step 9 offline integration tests: the real Step 3-8 chain with fake search and no network."""

from __future__ import annotations

import dataclasses
from types import SimpleNamespace

import pytest

from app.services.analysis_pipeline import STAGES, AnalysisPipeline, build_default_pipeline
from app.services.evidence_analysis import EvidenceAnalyzer
from app.services.evidence_retrieval import EvidenceRetriever
from app.services.explanations import ExplanationService
from app.services.search_provider import SearchError, SearchHit, SearchResponse

CLAIM_TEXT = ('Scientists discovered a new battery technology in 2025. '
              'It can charge a phone in five seconds.')

HIT = SearchHit(
    url='https://example.org/battery?utm_source=x#top',
    title='Scientists discover new battery technology',
    snippet='Scientists discovered a new battery technology in 2025 that can charge a phone in five seconds.',
    published_date='2025-03-01',
    language='en',
)


class FakeSearch:
    """Deterministic provider; counts calls and can fail on demand."""

    name = 'fake'

    def __init__(self, *, hits=(HIT,), error: str | None = None, boom: Exception | None = None):
        self.hits = tuple(hits)
        self.error = error
        self.boom = boom
        self.calls = 0

    def search(self, query, *, limit):
        self.calls += 1
        if self.boom is not None:
            raise self.boom
        if self.error is not None:
            raise SearchError(self.error)
        return SearchResponse(self.hits, request_id='req-1')


class Exploding:
    """Stands in for any Step 5/6/8 component, raising the given exception from its entry point."""

    provider = None

    def __init__(self, exc: Exception):
        self.exc = exc

    def retrieve(self, document):
        raise self.exc

    def analyze(self, evidence):
        raise self.exc

    def explain(self, scoring, *, language='en'):
        raise self.exc


def _pipeline(search=None, *, analyzer=None, explainer=None, retriever=None) -> AnalysisPipeline:
    return AnalysisPipeline(
        retriever=retriever or EvidenceRetriever(search or FakeSearch()),
        analyzer=analyzer or EvidenceAnalyzer(),
        explainer=explainer or ExplanationService(),
    )


def _stage(result, name):
    return next(record for record in result.stages if record.stage == name)


def test_full_run_records_every_stage_in_order_and_preserves_upstream_objects():
    result = _pipeline().run(CLAIM_TEXT, language='fr')

    assert [record.stage for record in result.stages] == list(STAGES)
    assert all(record.duration_ms >= 0 for record in result.stages)
    assert result.total_duration_ms >= 0
    assert result.preprocessing is not None and result.extraction is not None
    assert result.context is not None and result.evidence is not None
    assert result.analysis is not None and result.scoring is not None
    assert result.evidence.context is result.context  # Step 5 keeps the exact Step 4 object
    assert result.analysis.evidence is result.evidence  # Step 6 keeps the exact Step 5 object
    assert result.explanations.scoring is result.scoring  # Step 8 keeps the exact Step 7 object
    assert result.language == 'fr'
    assert result.input_characters == len(CLAIM_TEXT)
    assert len(result.scoring.claims) >= 2  # the two factual sentences stay separate claims
    assert len(result.claims) == len(result.scoring.claims)


def test_explanation_references_point_only_to_retrieved_candidates():
    result = _pipeline().run(CLAIM_TEXT)

    candidate_ids = {candidate.evidence_id
                     for item in result.evidence.claims for candidate in item.candidates}
    assert candidate_ids, 'fixture must produce at least one retrieved candidate'
    for explanation in result.claims:
        for reference in explanation.references:
            assert reference.evidence_id in candidate_ids
            assert reference.url is None or reference.url.startswith('https://example.org/battery')


def test_source_url_and_provenance_survive_the_chain_unmodified():
    result = _pipeline().run(CLAIM_TEXT)

    candidates = [c for item in result.evidence.claims for c in item.candidates]
    assert candidates
    assert all(c.primary.hit.url == HIT.url for c in candidates)  # original URL, fragment and all
    assert all(c.canonical_url == 'https://example.org/battery' for c in candidates)


def test_no_results_is_an_honest_insufficient_outcome_not_an_error():
    result = _pipeline(FakeSearch(hits=())).run(CLAIM_TEXT)

    assert result.scoring is not None
    assert result.explanations is not None
    assert all(not claim.references for claim in result.claims)
    assert _stage(result, 'retrieve').status == 'ok'
    assert result.status == 'ok'


def test_unexpected_retrieval_exception_falls_back_and_downstream_still_runs():
    secret = 'SECRET-PROVIDER-BODY-123'
    result = _pipeline(retriever=Exploding(RuntimeError(secret)),
                       analyzer=EvidenceAnalyzer()).run(CLAIM_TEXT)

    retrieve = _stage(result, 'retrieve')
    assert retrieve.status == 'degraded'
    assert 'retrieve_failed' in retrieve.warnings and 'fallback_used' in retrieve.warnings
    assert result.evidence is not None and result.evidence.searches_attempted == 0
    assert _stage(result, 'analyze').status == 'ok'
    assert result.scoring is not None and result.explanations is not None
    assert result.status == 'degraded'
    assert secret not in repr(result.warnings) and secret not in repr(result.stages)


def test_one_provider_error_does_not_stop_other_stages():
    result = _pipeline(FakeSearch(boom=RuntimeError('raw body: sk-secret'))).run(CLAIM_TEXT)

    assert result.scoring is not None
    assert result.explanations is not None
    assert 'sk-secret' not in repr(result.stages) and 'sk-secret' not in repr(result.evidence)


def test_rate_limit_is_recorded_as_a_safe_degraded_warning():
    result = _pipeline(FakeSearch(error='rate_limited')).run(CLAIM_TEXT)

    retrieve = _stage(result, 'retrieve')
    assert retrieve.status == 'degraded'
    assert 'search_rate_limited' in retrieve.warnings
    assert result.scoring is not None
    assert result.status == 'degraded'


def test_analysis_crash_uses_unassessed_fallback_and_scoring_still_runs():
    result = _pipeline(analyzer=Exploding(ValueError('internal'))).run(CLAIM_TEXT)

    analyze = _stage(result, 'analyze')
    assert analyze.status == 'degraded' and 'fallback_used' in analyze.warnings
    assert all(assessment.assessments == ()
               for assessment in result.analysis.claims)
    assert result.scoring is not None


def test_explanation_crash_keeps_scores_and_marks_stage_failed():
    result = _pipeline(explainer=Exploding(ValueError('internal'))).run(CLAIM_TEXT)

    assert result.scoring is not None
    assert result.explanations is None
    assert result.claims == ()
    assert _stage(result, 'explain').status == 'failed'
    assert result.status == 'degraded'


def test_failed_preprocessing_skips_downstream_stages(monkeypatch):
    import app.services.analysis_pipeline as module

    def broken(text):
        raise ValueError('boom')

    monkeypatch.setattr(module, 'preprocess_text', broken)
    result = _pipeline().run(CLAIM_TEXT)

    assert _stage(result, 'preprocess').status == 'failed'
    assert all(_stage(result, name).status == 'skipped' for name in STAGES[1:])
    assert result.scoring is None and result.status == 'failed'


def test_empty_input_produces_no_claims_without_raising():
    result = _pipeline().run('   ')

    assert result.claims == ()
    assert result.scoring is None or result.scoring.claims == ()


def test_missing_keys_run_offline_with_explicit_warnings():
    config = SimpleNamespace(
        tavily_api_key=None, tavily_timeout_seconds=4,
        glm_api_key=None, glm_base_url='https://open.bigmodel.cn/api/paas/v4',
        glm_model='glm-5.3-flash', glm_timeout_seconds=8,
    )
    result = build_default_pipeline(config).run(CLAIM_TEXT)

    assert 'search_not_configured' in result.warnings
    assert result.analysis.fetches_attempted == 0  # fetching is opt-in and was not enabled
    assert result.claims and all(claim.source == 'template' for claim in result.claims)
    assert result.status == 'degraded'


def test_unsupported_language_is_flagged_and_not_searched():
    search = FakeSearch()
    result = _pipeline(search).run('Ein neues Batterie-System wurde 2025 entwickelt.')

    assert search.calls == 0 or all(
        item.status in {'unsupported_language', 'no_query'} for item in result.evidence.claims)
    assert result.scoring is not None


def test_pipeline_result_is_immutable():
    result = _pipeline().run(CLAIM_TEXT)

    with pytest.raises(dataclasses.FrozenInstanceError):
        result.language = 'fr'
    with pytest.raises(dataclasses.FrozenInstanceError):
        result.stages[0].status = 'failed'
