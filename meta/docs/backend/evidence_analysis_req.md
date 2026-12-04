---
SECTION_ID: docs.backend.evidence_analysis_req
TYPE: note
---

# Evidence analysis

KIND: spec
IMPL: backend/app/services/source_acquisition.py, backend/app/services/source_text.py, backend/app/services/evidence_comparison.py, backend/app/services/evidence_analysis.py
TESTS: backend/tests/test_source_acquisition.py, backend/tests/test_evidence_analysis.py
TEST_RUN: 50 tests, 50/50 green in the 1.65s full backend suite (2026-12-04)

## Requirements
- R1. Opt-in source acquisition SHALL only fetch HTTP(S) on default ports, reject non-public destinations before connecting, pin the approved address, and apply the same policy to every redirect. It SHALL bound time, redirects, response size and document fetches and return safe failure codes.
- R2. Acquisition SHALL accept identity-encoded HTML/plain text only, extract readable text without executing markup, and preserve URL and content provenance.
- R3. Each candidate SHALL be assessed independently in EN/FR/MSA, distinguishing direct statements, narrowly scoped explicit denials, and insufficient evidence. Unsupported language combinations, ambiguous context, conflicting passages and snippet-only evidence SHALL abstain. These labels are not truth verdicts.
- R4. Results SHALL preserve upstream objects, exact excerpt offsets in the selected page text or original snippet, origin, provenance, dates, timestamps and method. The API SHALL remain unchanged.

## Test cases
- TC1 (R1): Fake DNS and transport exercise public address pinning, non-public rejection, redirect validation, limits and failure isolation.
- TC2 (R2): HTML cleanup and malformed markup, plain text, unsupported media and oversized bodies.
- TC3 (R3): Multilingual literal assertions and denials; topical overlap, changed dates and quantities, attribution, conflict and unsupported languages abstain.
- TC4 (R3, R4): Mixed document, snippet fallback, failed and successful sources together, exact Unicode excerpts and provenance.

## Integration and limits

Call `EvidenceAnalyzer().analyze(evidence_result)` for offline snippet inspection or `EvidenceAnalyzer(PublicSourceFetcher()).analyze(evidence_result)` to opt into outbound requests. The default is eight serial fetch attempts per document, cached by original URL, with up to three redirects, four seconds per source including DNS, and a 256 KiB body limit. Apply deployment egress controls too: application IP checks cannot identify private services reachable through a public address or a deployment-specific route. Never render extracted text as trusted HTML.

Offsets are half-open Unicode character indices into `content_text`, either readable page text or the exact original snippet—not HTTP bytes or the submitted claim. Publication dates and search timestamps come from Step 5; they are not verified against the page. A failed redirect records the last attempted public URL, not the blocked destination.

Rules recognize literal same-language propositions and selected explicit negations, not arbitrary paraphrases, translations, or source reliability. A changed date or quantity can indicate a different event or measurement, so it is flagged rather than automatically called a contradiction. Mixed documents are handled claim by claim; inseparable mixed-language propositions abstain. HTML extraction is heuristic and does not render CSS or JavaScript; compressed responses and unsupported formats are not fetched as evidence.
