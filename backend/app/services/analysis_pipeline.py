"""Step 9: end-to-end orchestration of Steps 2-8.

Each stage consumes the exact upstream object produced by the previous stage and
never rewrites it. Stage failures are isolated: an exception becomes a stage
record with a safe warning code (the exception text is never stored) and the
pipeline continues with an explicit fallback where an honest one exists.
Otherwise downstream stages are recorded as skipped.

Stage statuses:
- ok: the stage ran; warnings (for example, a missing API key) may still be listed.
- degraded: the stage used a fallback, or retrieval produced incomplete evidence.
- failed: the stage raised and no fallback exists.
- skipped: an upstream stage failed, so this stage did not run.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from functools import partial
from typing import Any, Callable, Literal

from app.config import Settings, settings
from app.services.claim_extractor import ExtractionResult, extract_claims
from app.services.entity_context import ContextResult, enrich_claims
from app.services.evidence_analysis import AnalysisResult, ClaimAssessment, EvidenceAnalyzer
from app.services.evidence_queries import QUERY_LANGUAGES
from app.services.evidence_retrieval import ClaimEvidence, EvidenceResult, EvidenceRetriever
from app.services.evidence_scoring import ScoringResult, score_analysis
from app.services.explanation_provider import GlmFlashExplanationProvider
from app.services.explanations import ClaimExplanation, ExplanationResult, ExplanationService
from app.services.search_provider import TavilySearchProvider
from app.services.source_acquisition import PublicSourceFetcher
from app.services.text_preprocessor import PreprocessingResult, preprocess_text

__all__ = ['STAGES', 'AnalysisPipeline', 'PipelineResult', 'StageRecord', 'build_default_pipeline']

logger = logging.getLogger(__name__)

STAGES = ('preprocess', 'extract', 'context', 'retrieve', 'analyze', 'score', 'explain')
StageStatus = Literal['ok', 'degraded', 'failed', 'skipped']
PipelineStatus = Literal['ok', 'degraded', 'failed']

# Retrieval outcomes that mean evidence for a claim is incomplete (not merely absent).
_INCOMPLETE_RETRIEVAL = frozenset({'partial', 'unavailable', 'failed'})
_NORMAL_ATTEMPTS = frozenset({'ok', 'empty', 'budget_exhausted'})


@dataclass(frozen=True)
class StageRecord:
    stage: str
    status: StageStatus
    duration_ms: float
    warnings: tuple[str, ...] = ()


@dataclass(frozen=True)
class PipelineResult:
    """One immutable end-to-end result. Every upstream object is preserved unchanged."""

    language: str  # requested explanation language, independent of claim language
    input_characters: int
    preprocessing: PreprocessingResult | None
    extraction: ExtractionResult | None
    context: ContextResult | None
    evidence: EvidenceResult | None
    analysis: AnalysisResult | None
    scoring: ScoringResult | None
    explanations: ExplanationResult | None
    stages: tuple[StageRecord, ...]
    total_duration_ms: float

    @property
    def status(self) -> PipelineStatus:
        if self.scoring is None:
            return 'failed'
        if any(record.status in {'degraded', 'failed', 'skipped'} for record in self.stages):
            return 'degraded'
        return 'ok'

    @property
    def warnings(self) -> tuple[str, ...]:
        return tuple(dict.fromkeys(w for record in self.stages for w in record.warnings))

    @property
    def claims(self) -> tuple[ClaimExplanation, ...]:
        return self.explanations.explanations if self.explanations is not None else ()


class AnalysisPipeline:
    """Connect Steps 2-8 with injected, provider-independent components."""

    def __init__(self, *, retriever: EvidenceRetriever, analyzer: EvidenceAnalyzer,
                 explainer: ExplanationService):
        self.retriever = retriever
        self.analyzer = analyzer
        self.explainer = explainer

    def run(self, text: str, *, language: str = 'en') -> PipelineResult:
        started = time.perf_counter()
        records: list[StageRecord] = []
        preprocessed = _attempt(records, 'preprocess', preprocess_text, text)
        extraction = _after(records, 'extract', preprocessed, extract_claims)
        context = _after(records, 'context', extraction, enrich_claims)
        evidence = _after(records, 'retrieve', context, self.retriever.retrieve,
                          fallback=partial(_unretrieved, provider=_provider_name(self.retriever)),
                          summarize=_summarize_retrieval)
        analysis = _after(records, 'analyze', evidence, self.analyzer.analyze, fallback=_unanalyzed)
        scoring = _after(records, 'score', analysis, score_analysis)
        explanations = _after(records, 'explain', scoring, self.explainer.explain,
                              summarize=_summarize_explanations, language=language)
        return PipelineResult(
            language=language,
            input_characters=len(text) if isinstance(text, str) else 0,
            preprocessing=preprocessed, extraction=extraction, context=context, evidence=evidence,
            analysis=analysis, scoring=scoring, explanations=explanations,
            stages=tuple(records), total_duration_ms=_elapsed(started),
        )


def build_default_pipeline(config: Settings = settings, *, fetch_sources: bool = False) -> AnalysisPipeline:
    """Wire the real providers from configuration.

    Missing keys do not raise: Tavily reports `not_configured` for every search and
    the explanation provider reports `not_configured`, which the existing services
    turn into explicit limitations and deterministic templates. Source fetching is
    opt-in, as in Step 6.
    """
    fetcher = PublicSourceFetcher() if fetch_sources else None
    return AnalysisPipeline(
        retriever=EvidenceRetriever(TavilySearchProvider(config)),
        analyzer=EvidenceAnalyzer(fetcher),
        explainer=ExplanationService(GlmFlashExplanationProvider(config)),
    )


# ---------------------------------------------------------------------------
# Stage helpers
# ---------------------------------------------------------------------------

def _elapsed(start: float) -> float:
    return round((time.perf_counter() - start) * 1000, 3)


def _attempt(records: list[StageRecord], name: str, func: Callable[..., Any], *args: Any,
             fallback: Callable[..., Any] | None = None,
             summarize: Callable[[Any], tuple[StageStatus, tuple[str, ...]]] | None = None,
             **kwargs: Any) -> Any:
    start = time.perf_counter()
    try:
        value = func(*args, **kwargs)
    except Exception as error:  # isolate every stage; only the class name is logged
        logger.warning('analysis pipeline stage %s failed (%s)', name, type(error).__name__)
        if fallback is None:
            records.append(StageRecord(name, 'failed', _elapsed(start), (f'{name}_failed',)))
            return None
        records.append(StageRecord(name, 'degraded', _elapsed(start), (f'{name}_failed', 'fallback_used')))
        return fallback(*args)
    status, warnings = summarize(value) if summarize else ('ok', ())
    records.append(StageRecord(name, status, _elapsed(start), warnings))
    return value


def _after(records: list[StageRecord], name: str, upstream: Any, func: Callable[..., Any],
           **kwargs: Any) -> Any:
    """Run a stage only when its upstream output exists; otherwise record it as skipped."""
    if upstream is None:
        records.append(StageRecord(name, 'skipped', 0.0, (f'{name}_skipped_upstream_failed',)))
        return None
    return _attempt(records, name, func, upstream, **kwargs)


def _provider_name(retriever: EvidenceRetriever) -> str:
    name = getattr(getattr(retriever, 'provider', None), 'name', 'unknown')
    return name if isinstance(name, str) else 'unknown'


def _unretrieved(context: ContextResult, *, provider: str) -> EvidenceResult:
    """Fallback after a retrieval crash: every supported claim is explicitly `failed`."""
    claims = tuple(
        ClaimEvidence(item, 'failed' if item.claim.language in QUERY_LANGUAGES else 'unsupported_language')
        for item in context.claims
    )
    return EvidenceResult(context, provider, claims, 0)


def _unanalyzed(evidence: EvidenceResult) -> AnalysisResult:
    """Fallback after an analysis crash: candidates stay retrieved but unassessed (insufficient)."""
    return AnalysisResult(evidence, tuple(ClaimAssessment(item, ()) for item in evidence.claims), 0)


def _summarize_retrieval(evidence: EvidenceResult) -> tuple[StageStatus, tuple[str, ...]]:
    degraded = False
    codes: list[str] = []
    for item in evidence.claims:
        if item.status in _INCOMPLETE_RETRIEVAL:
            degraded = True
            codes.append(f'retrieval_{item.status}')
        codes.extend(f'search_{attempt.status}' for attempt in item.attempts
                     if attempt.status not in _NORMAL_ATTEMPTS)
    return ('degraded' if degraded else 'ok'), tuple(dict.fromkeys(codes))


def _summarize_explanations(result: ExplanationResult) -> tuple[StageStatus, tuple[str, ...]]:
    # Template fallback is the designed path for an optional LLM, so the stage stays `ok`.
    codes = (w for item in result.explanations for w in item.warnings)
    return 'ok', tuple(dict.fromkeys(codes))
