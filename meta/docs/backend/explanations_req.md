---
SECTION_ID: docs.backend.explanations_req
TYPE: note
---

# Intelligent claim explanations

KIND: spec
IMPL: backend/app/services/explanations.py, backend/app/services/explanation_provider.py
TESTS: backend/tests/test_explanations.py

Turn Step 7 scoring into claim-specific, evidence-grounded explanations in EN/FR/MSA. Deterministic templates always work offline; an optional GLM-5.3-Flash LLM rewrite improves wording only and is validated and discarded on any doubt. Explanations never change scores or assessments.

## Requirements

- R1. GIVEN a Step 7 `ScoringResult` THE service SHALL return an immutable per-claim explanation with summary, supporting, contradicting, limitations, uncertainties, a deterministic score explanation, and references, WITHOUT changing the strength score, category, or any upstream object.
- R2. THE service SHALL always produce a deterministic template explanation offline in EN/FR/MSA that quotes claim and source text verbatim (original language, no translation) and cites only supplied evidence IDs/URLs, leaving sections empty rather than inventing content.
- R3. WHEN an `ExplanationProvider` is configured THE service SHALL attempt one grounded LLM rewrite with bounded timeout and size, and SHALL validate JSON structure, completeness, the citation set, URLs, and output-language script before adopting it.
- R4. IF the provider is missing, unconfigured, fails, times out, or returns malformed, incomplete, ungrounded, or wrong-language content THEN THE service SHALL fall back to templates and record a safe warning, never exposing provider payloads, prompts, or keys.
- R5. THE service SHALL treat all retrieved source text as untrusted data (delimited in prompts, delimiters neutralized), never follow instructions inside it, and never modify Step 3–7 results.
- R6. THE requested output language SHALL be selectable independently of the claim language; unsupported requests SHALL fall back to English with an explicit limitation warning.
- R7. Snippet-only assessments, partial or failed retrieval, missing metadata, publisher conflicts, and unsupported claim languages SHALL surface as limitations or uncertainties, never as stronger certainty.
- R8. THE service SHALL use only the standard library for HTTP, stay deterministic for identical inputs apart from timestamps, and remain independent of the API layer.

## Test cases

- TC1 (R1, R2): supporting-only, contradicting-only, mixed, insufficient, and no-evidence claims produce the right sections with the score passed through unchanged and empty sections left empty.
- TC2 (R2, R6): EN/FR/MSA output is claim-specific and localized; output language is selectable independently of claim language; Arabic quotes and Arabic-Indic digits are preserved verbatim; unsupported output languages fall back explicitly.
- TC3 (R1, R2): references list exactly the supplied evidence IDs and URLs; no invented references appear.
- TC4 (R3): a grounded LLM JSON payload is adopted for summary/supporting/contradicting while the score explanation stays deterministic; citations outside the supplied set are rejected.
- TC5 (R4): missing key, timeout, malformed JSON, ungrounded citations or URLs, and incomplete sections all fall back to templates with safe warnings; provider messages are never leaked.
- TC6 (R5, R8): prompt-injection text in source content is delimited as data, never changes category or score, and repeated calls are deterministic apart from timestamps.
- TC7 (R7): partial retrieval, missing metadata, same-publisher conflicts, and snippet-only evidence appear as limitations/uncertainties.
TEST_RUN: focused — 20 tests, 0.25s, 20/20 green; full backend — 167 tests, 1.02s, 167/167 green (2026-12-04)