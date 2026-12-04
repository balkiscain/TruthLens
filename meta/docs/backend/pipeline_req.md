---
SECTION_ID: docs.backend.pipeline_req
TYPE: note
---

# End-to-end analysis orchestration

KIND: spec
IMPL: backend/app/services/analysis_pipeline.py
TESTS: backend/tests/test_analysis_pipeline.py
BENCH: backend/tests/benchmark_pipeline.py

Connect Steps 2–8 in one immutable run. Each stage consumes the exact upstream object, and stage failures are isolated with safe warning codes. `/api/analyze` is unchanged.

## Requirements

- R1. THE pipeline SHALL run preprocess → extract → context → retrieve → analyze → score → explain, passing each stage's unmodified output to the next.
- R2. WHEN a stage raises THE pipeline SHALL record a stage status and a safe warning code (never the exception text) and SHALL use an explicit fallback where one exists (retrieval, analysis), otherwise mark downstream stages `skipped`.
- R3. THE pipeline SHALL return one frozen `PipelineResult` with per-stage timings, deduplicated warnings, and a status of `ok`, `degraded`, or `failed`.
- R4. Missing Tavily or GLM keys SHALL run offline with the existing explicit `not_configured` limitations and template explanations.
- R5. Source fetching SHALL be opt-in (`fetch_sources`), as in Step 6.
- R6. The pipeline SHALL preserve claim IDs, evidence IDs, original source URLs, and provenance unchanged.
- R7. The pipeline SHALL add no dependencies and SHALL NOT call Transformers, Torch, spaCy, or sentence-transformers.

## Test cases

- TC1 (R1, R3): full run records all stages in order and keeps the exact upstream objects (identity checks).
- TC2 (R6): explanation references point only to retrieved candidates; original URL survives (fragment included).
- TC3 (R3): no results is an honest `ok` insufficient outcome.
- TC4 (R2, R3): retrieval exception falls back; analysis and scoring still run; secret text absent from output.
- TC5 (R2, R6): provider error and rate limit become safe `search_*` warnings.
- TC6 (R2): analysis crash uses the unassessed fallback; scoring still runs.
- TC7 (R2, R3): explanation crash keeps scores and marks `explain` failed.
- TC8 (R2): preprocessing failure skips downstream stages.
- TC9 (R2): empty input does not raise.
- TC10 (R4, R5): missing keys run offline with explicit warnings and template explanations; fetching stays off.
- TC11 (R7): unsupported language is not searched.
- TC12 (R3): `PipelineResult` and `StageRecord` are immutable.
TEST_RUN: focused — 14 tests, 0.36s, 14/14 green; full backend — 181 tests, 1.90s, 181/181 green
