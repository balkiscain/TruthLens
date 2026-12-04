"""Request/response schemas for the /api/analyze endpoint (Step 10).

The response is a JSON view of the Step 9 PipelineResult. Scores and assessments
describe the available evidence only; they are never probabilities or truth verdicts.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.config import settings

OutputLanguage = Literal['en', 'fr', 'ar']

ANALYSIS_DISCLAIMER = (
    'Evidence summaries describe retrieved sources only. They are not probabilities '
    'and not verdicts on whether a claim is true.'
)
SCORE_NOTE = (
    'Signed evidence-strength indicator from -100 to 100 over retrieved evidence. '
    'It is not a probability that the claim is true.'
)


class AnalysisRequest(BaseModel):
    text: str = Field(
        ...,
        description="Text to analyze",
        examples=["Scientists have discovered a new technology."],
    )
    language: OutputLanguage = Field(
        default='en',
        description="Language for explanations. Independent of the claim language.",
    )

    @field_validator("text")
    @classmethod
    def validate_text(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Text must not be empty or whitespace-only.")
        if len(value) > settings.max_text_length:
            raise ValueError(
                f"Text exceeds the maximum allowed length of {settings.max_text_length} characters."
            )
        return value


class SpanOut(BaseModel):
    text: str
    char_start: int
    char_end: int


class AnnotationOut(BaseModel):
    span: SpanOut
    kind: str
    value: str | None = None
    unit: str | None = None
    flags: list[str] = []


class RelationOut(BaseModel):
    action: SpanOut
    subject: SpanOut | None = None
    object: SpanOut | None = None
    qualifiers: list[SpanOut] = []


class ClaimContextOut(BaseModel):
    annotations: list[AnnotationOut]
    relations: list[RelationOut]
    qualifiers: list[SpanOut]
    flags: list[str]


class ClaimOut(BaseModel):
    claim_id: str
    text: str
    source_sentence: str
    char_start: int
    char_end: int
    language: str
    classification: str
    extraction_confidence: float  # heuristic extraction confidence, not truth probability
    reference: str | None = None
    resolved_subject: str | None = None  # annotation only; the claim text is never rewritten
    resolved_text: str | None = None
    flags: list[str] = []


class SkippedSegmentOut(BaseModel):
    text: str
    source_sentence: str
    char_start: int
    char_end: int
    language: str | None = None
    reason: str


class DocumentOut(BaseModel):
    document_language: str | None
    detected_languages: list[str]
    stats: dict[str, int]
    skipped: list[SkippedSegmentOut]


class StageOut(BaseModel):
    stage: str
    status: str
    duration_ms: float
    warnings: list[str]


class EvidenceOut(BaseModel):
    evidence_id: str
    claim_id: str
    provider: str
    title: str | None = None
    canonical_url: str
    original_url: str
    final_url: str | None = None
    domain: str | None = None
    publication_date: date | None = None
    retrieved_at: datetime
    assessment: str  # Step 6 candidate label: supports, contradicts, or insufficient
    reason: str
    explanation: str
    content_origin: str  # fetched_page, search_snippet, or none
    passage_language: str | None = None
    excerpts: list[str]  # exact source text, original language, never translated
    warnings: list[str]


class CoverageOut(BaseModel):
    retrieval_status: str
    searches_total: int
    searches_performed: int
    searches_succeeded: int
    searches_failed: int
    candidates_retrieved: int
    candidates_analyzed: int
    independent_domains: int


class ScoreOut(BaseModel):
    category: str
    strength_score: int
    score_note: str = SCORE_NOTE
    supporting_weight: float
    contradicting_weight: float
    support_evidence_ids: list[str]
    contradict_evidence_ids: list[str]
    insufficient_evidence_ids: list[str]
    excluded_evidence_ids: list[str]
    coverage: CoverageOut
    reasons: list[str]
    uncertainty: list[str]
    method: str


class ReferenceOut(BaseModel):
    evidence_id: str
    url: str | None = None
    domain: str | None = None
    disposition: str


class ExplanationOut(BaseModel):
    output_language: str
    source: str  # template or llm
    method: str
    summary: str
    supporting: list[str]
    contradicting: list[str]
    limitations: list[str]
    uncertainties: list[str]
    score_explanation: str
    references: list[ReferenceOut]
    warnings: list[str]
    generated_at: datetime


class CategoryOut(BaseModel):
    """Visual-routing category only. It never changes evidence, scores or truth assessments."""

    primary: str
    secondary: list[str] = []
    confidence: float  # heuristic lexicon confidence, not a probability
    matched_terms: list[str] = []
    method: str
    note: str = (
        'Category selects a visual environment only. It does not affect evidence, '
        'scores or whether the claim is true.'
    )


class CategoryGroupOut(BaseModel):
    category: str
    claim_ids: list[str]


class ClaimResultOut(BaseModel):
    claim: ClaimOut
    context: ClaimContextOut
    retrieval_status: str | None = None
    evidence: list[EvidenceOut]
    score: ScoreOut | None = None
    explanation: ExplanationOut | None = None
    category: CategoryOut | None = None  # added in the frontend milestone; optional for compatibility


class AnalysisResponse(BaseModel):
    status: Literal['ok', 'degraded', 'failed']
    language: str  # requested explanation language
    input_characters: int
    total_duration_ms: float
    warnings: list[str]
    stages: list[StageOut]
    disclaimer: str = ANALYSIS_DISCLAIMER
    document: DocumentOut | None = None
    claims: list[ClaimResultOut]
    category_groups: list[CategoryGroupOut] = []  # claims grouped by primary category, IDs preserved
