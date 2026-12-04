---
SECTION_ID: docs.backend.claims_req
TYPE: note
---

# Multilingual claim extraction

KIND: spec
IMPL: backend/app/services/claim_extractor.py, backend/app/services/claim_language.py
TESTS: backend/tests/test_claim_extractor.py
TEST_RUN: 23 claim tests, 23/23 green in the full backend run (2026-12-04)

Call `extract_claims(preprocess_text(raw))`. Language routing uses reusable rules, not a loaded model; unknown or inseparable mixed segments are skipped. Offsets are half-open Python character indices into `normalized_text`, not the raw input. The service preserves shared-subject compounds when they cannot be safely split and flags unresolved references rather than inventing antecedents. The hand-labeled fixtures are regressions, not an independent accuracy benchmark.

## Requirements

- R1. THE service SHALL consume PreprocessingResult and return immutable extracted claims, skips, language metadata and statistics without altering the API.
- R2. THE service SHALL identify supported languages at sentence or independent clause level (EN, FR, MSA); unsupported and uncertain segments SHALL be reported separately and never use default English rules.
- R3. THE service SHALL distinguish factual candidates from questions, instructions, opinions and vague statements, preserve general facts, and split only when both propositions can be extracted without rewriting or dropping shared qualifiers.
- R4. THE service SHALL preserve source sentences and exact Python character spans in normalized_text, including Arabic diacritics, RTL characters and Arabic-Indic digits.
- R5. THE service SHALL remove exact duplicates only; similar claims SHALL remain separate, with possible duplication flagged where detected.
- R6. THE service SHALL annotate pronoun ambiguity without altering claim text. Extraction confidence SHALL be a heuristic about the extraction, not truth probability.

## Test cases

- TC1 (R1, R2, R3): reviewed multilingual fixtures including general facts, mixed text, unsupported languages, uncertain input and non-claims.
- TC2 (R3, R4): segmentation and compound splits with decimal points, abbreviations, Unicode, dates, numbers and shared qualifiers.
- TC3 (R5): exact repetitions are removed while numeric, date and entity variants are retained.
- TC4 (R4, R6): exact source spans and stable IDs are preserved with conservative or ambiguous references.
