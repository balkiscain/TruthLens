---
SECTION_ID: docs.backend.evidence_req
TYPE: note
---

# Evidence retrieval

KIND: spec
IMPL: backend/app/services/evidence_queries.py, backend/app/services/search_provider.py, backend/app/services/evidence_retrieval.py
TESTS: backend/tests/test_evidence_retrieval.py
TEST_RUN: 32 tests, 32/32 green in the 1.46s full backend suite (2026-12-04)

## Requirements
- R1. THE service SHALL use Step 4 spans and claim wording to generate bounded, distinct EN/FR/MSA/mixed queries without translation or invented facts; unsupported claims SHALL be reported.
- R2. THE service SHALL use an injectable search contract, with a Tavily adapter using an environment key, bounded timeouts and explicit failure statuses. It SHALL limit requests per document, never fabricate hits, and preserve partial successes.
- R3. THE service SHALL return immutable evidence with stable claim-scoped IDs, canonical URLs, original hit URLs, provider/query provenance, UTC retrieval time and explicit missing metadata.
- R4. THE service SHALL explain lexical, entity, query and date relevance without estimating truth, filtering for agreement or assuming source quality.

## Test cases
- TC1 (R1): Source-backed multilingual queries, fallback without annotations, no redundancy, and unsupported languages.
- TC2 (R2): Fake provider success/empty/partial/budget cases; offline HTTP adapter configuration, failure and malformed response fixtures.
- TC3 (R3): URL deduplication and preserved query/URL/snippet/date provenance.
- TC4 (R4): Inspectable ranking, date signals and retention of contradictory candidates.
- TC5 (R2): Unexpected provider exceptions and unrecognized error codes produce only `provider_error`; later queries and claims still run.
- TC6 (R3): Fragment-only URL differences deduplicate without changing raw observations; encoded hashes in paths stay significant.
- TC7 (R3, R4): Preserve the highest-relevance primary. Use its parseable date if present, otherwise use the highest-relevance observation with a parseable date. Keep the date source and distinguish conflicting dates from equivalent formats.

Use `EvidenceRetriever(TavilySearchProvider()).retrieve(context_result)` with Step 4's `ContextResult`. The returned `EvidenceResult` preserves upstream skips and exposes per-query attempts and per-hit observations. The service is not wired into `/api/analyze`.

The default per-document budget is 12 serial searches, up to two per claim and five hits each. Searches do not retry; missing keys, authentication failures, and rate/usage limits stop further provider calls for that document. `TAVILY_API_KEY` enables Tavily; `TAVILY_TIMEOUT_SECONDS` is a socket timeout (default 5; above zero and at most 15), not a document-wide deadline. Calling the real adapter sends generated queries to Tavily; only enable it for text permitted to leave the application. [Tavily Search API](https://docs.tavily.com/documentation/api-reference/endpoint/search).

Canonical URLs are local deduplication keys, not canonical tags verified against a page. The service never dereferences result URLs. Tavily dates can reflect a last update; date matching is a weak publication-year signal. Provider language and dates are not guessed when missing, and source snippets are not verified quotations.
