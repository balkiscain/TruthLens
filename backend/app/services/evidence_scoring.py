"""Step 7: deterministic evidence-strength aggregation, never a truth probability."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Literal

from app.services.evidence_analysis import AnalysisResult, CandidateAssessment, ClaimAssessment

Category = Literal['strongly_supports', 'tends_to_support', 'mixed_or_conflicting',
                   'tends_to_contradict', 'strongly_contradicts', 'insufficient_evidence']

# Public, deterministic rules. No provider rank, domain reputation, or publication-date bonus.
_MIN_RELEVANCE = 0.15
_MIN_TOTAL_WEIGHT = 0.75
_STRONG_TOTAL_WEIGHT = 1.50
_STRONG_SCORE = 70
_TEND_SCORE = 30
_PAGE_FACTOR = 1.0
_SNIPPET_FACTOR = 0.35
_SCORE_SCALE_LIMIT = 100
_METHOD = 'independent_domain_weighted_balance_v1'
_SUPPORTED_LANGUAGES = frozenset({'en', 'fr', 'ar', 'mixed'})
_UNKNOWN_PUBLISHER = 'unknown-publisher'


@dataclass(frozen=True)
class EvidenceContribution:
    evidence_id: str
    claim_id: str
    canonical_url: str
    domain: str | None
    assessment: str
    content_origin: str
    relevance: float | None
    weight: float
    disposition: Literal['supporting', 'contradicting', 'insufficient', 'excluded']
    reason: str
    warnings: tuple[str, ...]


@dataclass(frozen=True)
class ScoreCoverage:
    retrieval_status: str
    searches_total: int
    searches_performed: int
    searches_succeeded: int
    searches_failed: int
    candidates_retrieved: int
    candidates_analyzed: int
    independent_domains: int


@dataclass(frozen=True)
class ClaimScore:
    """A transparent summary of available source assessments, not claim truth."""

    claim_assessment: ClaimAssessment
    category: Category
    strength_score: int  # signed evidence-strength indicator [-100, 100], not probability
    supporting_weight: float
    contradicting_weight: float
    support_evidence_ids: tuple[str, ...]
    contradict_evidence_ids: tuple[str, ...]
    insufficient_evidence_ids: tuple[str, ...]
    excluded_evidence_ids: tuple[str, ...]
    contributions: tuple[EvidenceContribution, ...]
    coverage: ScoreCoverage
    reasons: tuple[str, ...]
    uncertainty: tuple[str, ...]
    method: str = _METHOD

    @property
    def claim_id(self) -> str:
        return self.claim_assessment.evidence.context.claim.claim_id

    @property
    def claim(self):
        """The original Step 3 claim, unchanged."""
        return self.claim_assessment.evidence.context.claim


@dataclass(frozen=True)
class ScoringResult:
    analysis: AnalysisResult  # exact Step 6 input retained for full traceability
    claims: tuple[ClaimScore, ...]
    method: str = _METHOD


def score_analysis(analysis: AnalysisResult) -> ScoringResult:
    """Score each Step 6 claim independently, preserving all upstream objects."""
    return ScoringResult(analysis, tuple(_score_claim(item) for item in analysis.claims))


def _finite_relevance(item: CandidateAssessment) -> float | None:
    try:
        value = float(item.candidate.primary.relevance.score)
    except (AttributeError, TypeError, ValueError, OverflowError):
        return None
    if not math.isfinite(value):
        return None
    return min(1.0, max(0.0, value))


def _publisher(item: CandidateAssessment) -> str | None:
    value = (item.candidate.domain or '').strip().casefold().rstrip('.')
    return value or None


def _warning_set(item: CandidateAssessment) -> tuple[str, ...]:
    warnings = list(item.candidate.warnings) + list(item.warnings)
    date_values = {obs.hit.published_date for obs in item.candidate.observations if obs.hit.published_date}
    if len(date_values) > 1 and not any('date' in warning for warning in warnings):
        warnings.append('multiple_provider_date_values')
    if item.publication_date is None:
        warnings.append('missing_publication_date')
    if not item.candidate.primary.hit.title:
        warnings.append('missing_title')
    if not item.candidate.primary.hit.language:
        warnings.append('missing_source_language')
    if not item.original_url:
        warnings.append('missing_source_url')
    if item.content_origin == 'search_snippet':
        warnings.append('snippet_only_limited_source_content')
    return tuple(dict.fromkeys(warnings))


def _contribution(item: CandidateAssessment) -> EvidenceContribution:
    relevance = _finite_relevance(item)
    warnings = _warning_set(item)
    domain = _publisher(item)
    common = dict(evidence_id=item.evidence_id, claim_id=item.claim_id,
                  canonical_url=item.candidate.canonical_url, domain=domain,
                  assessment=item.assessment, content_origin=item.content_origin,
                  relevance=relevance, warnings=warnings)
    if item.assessment not in {'supports', 'contradicts'}:
        return EvidenceContribution(**common, weight=0.0, disposition='insufficient',
                                    reason=f"assessment_{item.assessment}_does_not_contribute")
    if item.content_origin not in {'fetched_page', 'search_snippet'}:
        return EvidenceContribution(**common, weight=0.0, disposition='excluded',
                                    reason='no_usable_source_content')
    if relevance is None:
        return EvidenceContribution(**common, weight=0.0, disposition='excluded',
                                    reason='relevance_missing_or_invalid')
    if relevance < _MIN_RELEVANCE:
        return EvidenceContribution(**common, weight=0.0, disposition='excluded',
                                    reason='below_minimum_relevance')
    source_factor = _PAGE_FACTOR if item.content_origin == 'fetched_page' else _SNIPPET_FACTOR
    weight = source_factor * (0.5 + 0.5 * relevance)
    return EvidenceContribution(**common, weight=round(weight, 6),
                                disposition='supporting' if item.assessment == 'supports' else 'contradicting',
                                reason='fetched_page_relevance_weighted' if item.content_origin == 'fetched_page'
                                else 'snippet_capped_and_relevance_weighted')


def _unique_urls(items: list[EvidenceContribution]) -> list[EvidenceContribution]:
    """One observation per canonical URL; retain the strongest eligible one."""
    groups: dict[str, list[int]] = {}
    for index, contribution in enumerate(items):
        groups.setdefault(contribution.canonical_url or f'unknown:{contribution.evidence_id}', []).append(index)
    result = list(items)
    for indices in groups.values():
        eligible = [i for i in indices if result[i].disposition in {'supporting', 'contradicting'}]
        if len(eligible) <= 1:
            for i in indices:
                if i not in eligible and len(indices) > 1 and result[i].disposition == 'insufficient':
                    result[i] = _replace_contribution(result[i], disposition='excluded', reason='duplicate_canonical_url')
            continue
        winner = max(eligible, key=lambda i: (result[i].weight, result[i].evidence_id))
        for index in indices:
            if index != winner and result[index].disposition in {'supporting', 'contradicting'}:
                result[index] = _replace_contribution(result[index], disposition='excluded', weight=0.0,
                                                       reason='duplicate_canonical_url')
    return result


def _replace_contribution(item: EvidenceContribution, **changes) -> EvidenceContribution:
    values = {field: getattr(item, field) for field in item.__dataclass_fields__}
    values.update(changes)
    return EvidenceContribution(**values)


def _publisher_deduplicate(items: list[EvidenceContribution]) -> list[EvidenceContribution]:
    """Count a publisher once; same-publisher disagreement is visible but contributes zero."""
    by_domain: dict[str, list[int]] = {}
    for index, item in enumerate(items):
        if item.disposition in {'supporting', 'contradicting'}:
            by_domain.setdefault(item.domain or _UNKNOWN_PUBLISHER, []).append(index)
    for indices in by_domain.values():
        stances = {items[index].disposition for index in indices}
        if len(stances) > 1:
            for index in indices:
                items[index] = _replace_contribution(items[index], disposition='excluded', weight=0.0,
                                                      reason='same_publisher_conflicting_assessments')
        elif len(indices) > 1:
            winner = max(indices, key=lambda index: (items[index].weight, items[index].evidence_id))
            for index in indices:
                if index != winner:
                    items[index] = _replace_contribution(items[index], disposition='excluded', weight=0.0,
                                                          reason='same_publisher_not_independent')
    return items


def _coverage(item: ClaimAssessment, analyzed: int, domains: int) -> ScoreCoverage:
    attempts = item.evidence.attempts
    failed_status = {'not_configured', 'timeout', 'network_error', 'rate_limited',
                     'authentication_error', 'malformed_response', 'provider_error', 'budget_exhausted'}
    return ScoreCoverage(
        retrieval_status=item.evidence.status,
        searches_total=len(attempts),
        searches_performed=sum(attempt.performed for attempt in attempts),
        searches_succeeded=sum(attempt.status in {'ok', 'empty'} for attempt in attempts),
        searches_failed=sum(attempt.status in failed_status for attempt in attempts),
        candidates_retrieved=len(item.evidence.candidates),
        candidates_analyzed=analyzed,
        independent_domains=domains,
    )


def _score_claim(item: ClaimAssessment) -> ClaimScore:
    contributions = [_contribution(candidate) for candidate in item.assessments]
    contributions = _publisher_deduplicate(_unique_urls(contributions))
    claim_language = item.evidence.context.claim.language
    supported_language = claim_language in _SUPPORTED_LANGUAGES
    if not supported_language:
        contributions = [_replace_contribution(c, disposition='excluded', weight=0.0,
                                                 reason='unsupported_claim_language')
                         if c.disposition in {'supporting', 'contradicting'} else c for c in contributions]

    supporting = [c for c in contributions if c.disposition == 'supporting']
    contradicting = [c for c in contributions if c.disposition == 'contradicting']
    insufficient = [c for c in contributions if c.disposition == 'insufficient']
    excluded = [c for c in contributions if c.disposition == 'excluded']
    support_weight = round(sum(c.weight for c in supporting), 6)
    contradict_weight = round(sum(c.weight for c in contradicting), 6)
    total = support_weight + contradict_weight
    domain_count = len({c.domain or _UNKNOWN_PUBLISHER for c in (*supporting, *contradicting)})
    if total:
        balance = (support_weight - contradict_weight) / total
        volume = min(1.0, total / 2.0)
        score = max(-_SCORE_SCALE_LIMIT, min(_SCORE_SCALE_LIMIT, round(100 * balance * volume)))
    else:
        score = 0

    attempts = item.evidence.attempts
    complete_retrieval = (item.evidence.status == 'ok' and bool(attempts)
                          and all(attempt.status in {'ok', 'empty'} for attempt in attempts))
    if not supported_language or total < _MIN_TOTAL_WEIGHT:
        category: Category = 'insufficient_evidence'
    elif support_weight >= 0.35 and contradict_weight >= 0.35:
        category = 'mixed_or_conflicting'
    elif (complete_retrieval and score >= _STRONG_SCORE and support_weight >= _STRONG_TOTAL_WEIGHT
          and len(supporting) >= 2):
        category = 'strongly_supports'
    elif (complete_retrieval and score <= -_STRONG_SCORE and contradict_weight >= _STRONG_TOTAL_WEIGHT
          and len(contradicting) >= 2):
        category = 'strongly_contradicts'
    elif score >= _TEND_SCORE:
        category = 'tends_to_support'
    elif score <= -_TEND_SCORE:
        category = 'tends_to_contradict'
    else:
        category = 'insufficient_evidence'

    reasons = [f"support_weight={support_weight:.3f}", f"contradict_weight={contradict_weight:.3f}",
               f"independent_domains={domain_count}", f"signed_strength={score}/100 (not probability)"]
    if category == 'mixed_or_conflicting':
        reasons.append('independent or same-source evidence includes material support and contradiction')
    elif category == 'insufficient_evidence':
        reasons.append('usable independent evidence is below the minimum or the claim language is unsupported')
    elif category.startswith('strongly_'):
        reasons.append('at least two independent domains, sufficient total weight, and strong net agreement')
    else:
        reasons.append('net evidence crosses the tendency threshold but not the strong-evidence threshold')
    if supporting:
        reasons.append('support comes only from Step 6 supporting assessments')
    if contradicting:
        reasons.append('contradiction comes only from Step 6 contradicting assessments')
    for contribution in contributions:
        if contribution.disposition in {'excluded', 'insufficient'}:
            reasons.append(f"{contribution.evidence_id}: {contribution.reason}")
    uncertainty = []
    status = item.evidence.status
    if status in {'partial', 'failed', 'unavailable', 'not_searched', 'no_query', 'unsupported_language'}:
        uncertainty.append(f'retrieval_{status}')
    if status in {'ok', 'empty'} and not item.evidence.candidates:
        uncertainty.append('search_returned_no_candidates')
    if item.evidence.candidates and not attempts:
        uncertainty.append('retrieval_attempts_missing')
    if any(c.content_origin == 'search_snippet' and c.disposition in {'supporting', 'contradicting'}
           for c in contributions):
        uncertainty.append('snippet_only_evidence_is_capped')
    if any('date' in warning for c in contributions for warning in c.warnings):
        uncertainty.append('publication_date_metadata_is_missing_or_conflicting_and_not_a_reliability_signal')
    if any(c.reason == 'same_publisher_conflicting_assessments' for c in contributions):
        uncertainty.append('same_publisher_has_conflicting_assessments')
    if excluded:
        uncertainty.append('some_candidates_were_excluded_or_deduplicated')
    if not supported_language:
        uncertainty.append('unsupported_claim_language')
    if not uncertainty and category != 'strongly_supports' and category != 'strongly_contradicts':
        uncertainty.append('evidence_strength_is_limited_or_not_conclusive')
    return ClaimScore(
        claim_assessment=item, category=category, strength_score=score,
        supporting_weight=support_weight, contradicting_weight=contradict_weight,
        support_evidence_ids=tuple(c.evidence_id for c in supporting),
        contradict_evidence_ids=tuple(c.evidence_id for c in contradicting),
        insufficient_evidence_ids=tuple(c.evidence_id for c in insufficient),
        excluded_evidence_ids=tuple(c.evidence_id for c in excluded),
        contributions=tuple(contributions), coverage=_coverage(item, len(item.assessments), domain_count),
        reasons=tuple(dict.fromkeys(reasons)), uncertainty=tuple(dict.fromkeys(uncertainty)),
    )


def score_strength(analysis: AnalysisResult) -> ScoringResult:
    """Convenience function; retained as a descriptive alias for score_analysis."""
    return score_analysis(analysis)
