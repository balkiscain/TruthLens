"""Map a Step 9 PipelineResult to the JSON-serializable /api/analyze response (Step 10).

Pure presentation: no scoring, retrieval or explanation logic lives here. Every ID,
URL, offset and excerpt is copied from the upstream dataclasses unchanged.
"""

from __future__ import annotations

from dataclasses import asdict
from enum import Enum
from typing import Any

from app.schemas.analysis_schema import (
    AnalysisResponse,
    AnnotationOut,
    CategoryGroupOut,
    CategoryOut,
    ClaimContextOut,
    ClaimOut,
    ClaimResultOut,
    CoverageOut,
    DocumentOut,
    EvidenceOut,
    ExplanationOut,
    ReferenceOut,
    RelationOut,
    ScoreOut,
    SkippedSegmentOut,
    SpanOut,
    StageOut,
)
from app.services.analysis_pipeline import PipelineResult
from app.services.category_classifier import ClaimCategory, classify_claims, group_by_primary
from app.services.entity_context import ClaimContext, Span


def build_analysis_response(result: PipelineResult) -> AnalysisResponse:
    """Build the public response. Claim order follows Step 4; missing stages stay empty."""
    scores = {item.claim_id: item for item in result.scoring.claims} if result.scoring else {}
    explanations = {item.claim_id: item for item in result.claims}
    statuses = {}
    assessments = {}
    if result.evidence is not None:
        statuses = {item.context.claim.claim_id: item.status for item in result.evidence.claims}
    if result.analysis is not None:
        assessments = {item.evidence.context.claim.claim_id: item.assessments for item in result.analysis.claims}

    contexts = result.context.claims if result.context else ()
    # Category is visual routing only: computed from claim text, never fed into scoring or evidence.
    categories = {item.claim_id: item for item in classify_claims(contexts)}

    claims = []
    for context in contexts:
        claim_id = context.claim.claim_id
        claims.append(ClaimResultOut(
            claim=_claim(context),
            context=_context(context),
            retrieval_status=_label(statuses[claim_id]) if claim_id in statuses else None,
            evidence=[_evidence(item) for item in assessments.get(claim_id, ())],
            score=_score(scores[claim_id]) if claim_id in scores else None,
            explanation=_explanation(explanations[claim_id]) if claim_id in explanations else None,
            category=_category(categories[claim_id]) if claim_id in categories else None,
        ))

    return AnalysisResponse(
        status=result.status,
        language=result.language,
        input_characters=result.input_characters,
        total_duration_ms=result.total_duration_ms,
        warnings=list(result.warnings),
        stages=[StageOut(stage=s.stage, status=s.status, duration_ms=s.duration_ms, warnings=list(s.warnings))
                for s in result.stages],
        document=_document(result),
        claims=claims,
        category_groups=[CategoryGroupOut(category=g.category, claim_ids=list(g.claim_ids))
                         for g in group_by_primary(categories.values())],
    )


def _category(item: ClaimCategory) -> CategoryOut:
    return CategoryOut(primary=item.primary, secondary=list(item.secondary), confidence=item.confidence,
                       matched_terms=list(item.matched_terms), method=item.method)


def _label(value: Any) -> str:
    """Render enum-or-string labels as plain strings for JSON."""
    return str(value.value if isinstance(value, Enum) else value)


def _span(span: Span | None) -> SpanOut | None:
    if span is None:
        return None
    return SpanOut(text=span.text, char_start=span.char_start, char_end=span.char_end)


def _claim(context: ClaimContext) -> ClaimOut:
    claim = context.claim
    return ClaimOut(
        claim_id=claim.claim_id, text=claim.text, source_sentence=claim.source_sentence,
        char_start=claim.char_start, char_end=claim.char_end, language=claim.language,
        classification=claim.classification, extraction_confidence=claim.extraction_confidence,
        reference=claim.reference, resolved_subject=claim.resolved_subject,
        resolved_text=claim.resolved_text, flags=list(claim.flags),
    )


def _context(context: ClaimContext) -> ClaimContextOut:
    return ClaimContextOut(
        annotations=[AnnotationOut(span=_span(a.span), kind=a.kind, value=a.value, unit=a.unit,
                                   flags=list(a.flags)) for a in context.annotations],
        relations=[RelationOut(action=_span(r.action), subject=_span(r.subject), object=_span(r.object),
                               qualifiers=[_span(q) for q in r.qualifiers]) for r in context.relations],
        qualifiers=[_span(q) for q in context.qualifiers],
        flags=list(context.flags),
    )


def _evidence(item: Any) -> EvidenceOut:
    candidate = item.candidate
    return EvidenceOut(
        evidence_id=item.evidence_id, claim_id=item.claim_id, provider=candidate.primary.provider,
        title=candidate.primary.hit.title, canonical_url=candidate.canonical_url,
        original_url=item.original_url, final_url=item.final_url, domain=candidate.domain,
        publication_date=candidate.publication_date, retrieved_at=item.retrieved_at,
        assessment=_label(item.assessment), reason=item.reason, explanation=item.explanation,
        content_origin=item.content_origin, passage_language=item.passage_language,
        excerpts=[span.text for span in item.excerpts], warnings=list(item.warnings),
    )


def _score(item: Any) -> ScoreOut:
    return ScoreOut(
        category=item.category, strength_score=item.strength_score,
        supporting_weight=item.supporting_weight, contradicting_weight=item.contradicting_weight,
        support_evidence_ids=list(item.support_evidence_ids),
        contradict_evidence_ids=list(item.contradict_evidence_ids),
        insufficient_evidence_ids=list(item.insufficient_evidence_ids),
        excluded_evidence_ids=list(item.excluded_evidence_ids),
        coverage=CoverageOut(**asdict(item.coverage)), reasons=list(item.reasons),
        uncertainty=list(item.uncertainty), method=item.method,
    )


def _explanation(item: Any) -> ExplanationOut:
    return ExplanationOut(
        output_language=item.output_language, source=item.source, method=item.method,
        summary=item.summary, supporting=list(item.supporting), contradicting=list(item.contradicting),
        limitations=list(item.limitations), uncertainties=list(item.uncertainties),
        score_explanation=item.score_explanation,
        references=[ReferenceOut(evidence_id=r.evidence_id, url=r.url, domain=r.domain,
                                 disposition=r.disposition) for r in item.references],
        warnings=list(item.warnings), generated_at=item.generated_at,
    )


def _document(result: PipelineResult) -> DocumentOut | None:
    extraction = result.extraction
    if extraction is None:
        return None
    return DocumentOut(
        document_language=extraction.document_language,
        detected_languages=list(extraction.detected_languages),
        stats=asdict(extraction.stats),
        skipped=[SkippedSegmentOut(**asdict(segment)) for segment in extraction.skipped],
    )
