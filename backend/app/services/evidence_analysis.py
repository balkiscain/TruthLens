"""Step 6: candidate assessments, never document-level truth verdicts."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timezone
from typing import Literal, Protocol

from app.services.entity_context import Span
from app.services.evidence_comparison import Assessment, compare
from app.services.evidence_retrieval import ClaimEvidence, EvidenceCandidate, EvidenceObservation, EvidenceResult
from app.services.source_acquisition import SourceContent

_METHOD = 'direct_statement_rules_v1'
_EXPLANATIONS = {
    'direct_matching_statement': 'A complete passage states the same proposition, including its explicit details.',
    'direct_explicit_denial': 'A complete passage explicitly negates the matching proposition.',
    'conflicting_passages': 'The source contains both a matching statement and a direct denial.',
    'conflicting_details': 'The source contains a direct statement or denial alongside a changed claim detail.',
    'different_temporal_detail': 'A similar passage gives a different date or period and may describe another event.',
    'different_quantity_or_unit': 'A similar passage changes a quantity or unit; the same measurement and scope are not established.',
    'unsupported_claim_language': 'The claim language is not supported for direct comparison.',
    'unsupported_or_uncertain_language_pair': 'No direct passage could be matched in the claim language; cross-language comparison is not supported.',
    'ambiguous_claim_context': 'The claim has unresolved context, ambiguous values, or phrasing outside these rules.',
    'no_direct_statement': 'No complete passage directly states or denies the claim under these rules.',
    'snippet_only': 'Only a search-result snippet is available. It is not a verified passage from the source page.',
    'no_source_content': 'No usable page text or search snippet was available.',
    'candidate_claim_mismatch': 'This candidate does not belong to the supplied claim.',
}


class SourceFetcher(Protocol):
    def fetch(self, url: str) -> SourceContent: ...


@dataclass(frozen=True)
class CandidateAssessment:
    claim_id: str
    candidate: EvidenceCandidate
    assessment: Assessment
    reason: str
    explanation: str
    excerpts: tuple[Span, ...]
    content_origin: Literal['fetched_page', 'search_snippet', 'none']
    content_text: str | None  # exact reference string for excerpt offsets
    observation: EvidenceObservation  # the selected URL or snippet's exact provider observation
    source: SourceContent
    claim_language: str
    passage_language: str | None
    analyzed_at: datetime
    warnings: tuple[str, ...]
    method: str = _METHOD

    @property
    def evidence_id(self) -> str:
        return self.candidate.evidence_id

    @property
    def original_url(self) -> str:
        return self.observation.hit.url

    @property
    def final_url(self) -> str | None:
        return self.source.final_url

    @property
    def publication_date(self) -> date | None:
        return self.candidate.publication_date

    @property
    def retrieved_at(self) -> datetime:
        return self.observation.retrieved_at

    @property
    def reported_language(self) -> str | None:
        return self.observation.hit.language


@dataclass(frozen=True)
class ClaimAssessment:
    evidence: ClaimEvidence
    assessments: tuple[CandidateAssessment, ...]


@dataclass(frozen=True)
class AnalysisResult:
    evidence: EvidenceResult
    claims: tuple[ClaimAssessment, ...]
    fetches_attempted: int


class EvidenceAnalyzer:
    """Analyze in retrieval order. Without an explicit fetcher, never use the network."""

    def __init__(self, fetcher: SourceFetcher | None = None, *, max_fetches: int = 8):
        if type(max_fetches) is not int or not 0 <= max_fetches <= 16:
            raise ValueError('max_fetches must be 0–16')
        self.fetcher = fetcher
        self.max_fetches = max_fetches

    def analyze(self, evidence: EvidenceResult) -> AnalysisResult:
        cache: dict[str, SourceContent] = {}
        claims = []
        for item in evidence.claims:
            assessments = []
            for candidate in item.candidates:
                if candidate.claim_id != item.context.claim.claim_id:
                    source = SourceContent(candidate.primary.hit.url, None, 'not_attempted')
                else:
                    source = self._source(candidate.primary.hit.url, cache)
                assessments.append(_assess(item, candidate, source))
            claims.append(ClaimAssessment(item, tuple(assessments)))
        return AnalysisResult(evidence, tuple(claims), len(cache))

    def _source(self, url: str, cache: dict[str, SourceContent]) -> SourceContent:
        if url in cache:
            return cache[url]
        if self.fetcher is None:
            return SourceContent(url, None, 'fetch_disabled')
        if len(cache) >= self.max_fetches:
            return SourceContent(url, None, 'fetch_budget_exhausted')
        try:
            source = self.fetcher.fetch(url)
            if not isinstance(source, SourceContent) or source.original_url != url:
                source = SourceContent(url, None, 'fetch_error')
        except Exception:
            # Never disclose injected adapter errors or their response bodies.
            source = SourceContent(url, None, 'fetch_error')
        cache[url] = source
        return source


def _assess(item: ClaimEvidence, candidate: EvidenceCandidate, source: SourceContent) -> CandidateAssessment:
    claim = item.context.claim
    observation = candidate.primary
    origin: Literal['fetched_page', 'search_snippet', 'none'] = 'none'
    text = None
    excerpts = ()
    language = None
    assessment: Assessment = 'insufficient'
    warnings = list(candidate.warnings)
    if source.status != 'ok':
        warnings.append(source.status)
    if candidate.claim_id != claim.claim_id:
        reason = 'candidate_claim_mismatch'
    elif source.status == 'ok' and source.text:
        origin, text = 'fetched_page', source.text
        result = compare(item.context, text)
        assessment, reason, excerpts, language = result.assessment, result.reason, result.excerpts, result.passage_language
    else:
        observation = next((obs for obs in (candidate.primary, *candidate.observations)
                            if obs.hit.snippet and obs.hit.snippet.strip()), candidate.primary)
        snippet = observation.hit.snippet
        if snippet and snippet.strip():
            origin, text = 'search_snippet', snippet
            reason = 'snippet_only'
            warnings.append(reason)
            if len(text) <= 4096:
                result = compare(item.context, text)
                excerpts, language = result.excerpts, result.passage_language
        else:
            reason = 'no_source_content'
    return CandidateAssessment(claim.claim_id, candidate, assessment, reason, _EXPLANATIONS[reason], excerpts,
                               origin, text, observation, source, claim.language, language, datetime.now(timezone.utc),
                               tuple(dict.fromkeys(warnings)))
