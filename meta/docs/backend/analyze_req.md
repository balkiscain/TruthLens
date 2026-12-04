---
SECTION_ID: docs.backend.analyze_req
TYPE: note
---

# Analyze endpoint (Step 10: pipeline integration)

KIND: spec
IMPL: backend/app/api/routes.py, backend/app/api/analysis_view.py, backend/app/schemas/analysis_schema.py
TESTS: backend/tests/test_api.py, backend/tests/test_api_analyze.py
TEST_RUN: Step 10 focused 23 passed; full backend suite 198 passed (offline, no keys)

Step 10: /api/analyze runs the Step 9 AnalysisPipeline (preprocess to explain) and returns a JSON view of PipelineResult. Scores and assessments are evidence-strength indicators, never probabilities or truth verdicts.

## Requirements

- R1. WHEN a client sends POST /api/analyze with valid non-empty text THE backend SHALL run the pipeline and return HTTP 200 with status ok or degraded, the stage list, claims, evidence, scores, explanations and warnings.
- R2. WHEN the text is empty or whitespace-only THE backend SHALL reject it with HTTP 422 before running the pipeline.
- R3. WHEN the text length exceeds the configured maximum THE backend SHALL reject it with HTTP 422 naming the limit, before running the pipeline.
- R4. WHEN an unexpected internal error occurs THE backend SHALL return HTTP 500 with a generic message and no exception text, traceback, key or provider body.
- R5. WHEN Tavily or GLM keys are missing THE backend SHALL run offline with explicit warnings and template explanations, without a network call.
- R6. WHEN the response is produced THE backend SHALL keep claim IDs, evidence IDs, offsets and URLs unchanged from the pipeline and remain JSON-serializable.

## Test cases

- TC1 (R1): POST valid text, expect HTTP 200, status ok or degraded, input_characters echoed, claims present.
- TC2 (R2): POST {"text": ""}, expect HTTP 422.
- TC3 (R2): POST whitespace-only text, expect HTTP 422.
- TC4 (R3): POST text longer than the configured max, expect HTTP 422 mentioning the limit.
- TC5 (R1, R6): multi-claim analysis; claim/evidence IDs, offsets and URLs match the pipeline; response validates against the schema and is JSON-serializable.
- TC6 (R1): output language selection ("fr") is independent of the claim language.
- TC7 (R4): pipeline raises; expect HTTP 500 with the generic detail only.
- TC8 (R5): no Tavily/GLM keys; no network call; warnings search_not_configured and template explanations.

## Run and provider configuration

- Start: `cd backend` then `python -m uvicorn app.main:app --reload` (from the `backend` folder, so `app` is importable).
- Tests: `python -m pytest backend/tests -q` from the repository root. Tests are offline and need no keys.
- Config: copy `backend/.env.example` to `backend/.env`. Real keys go only in `.env` or the environment. `.env` is git-ignored.
- `TAVILY_API_KEY`: enables web search (Step 5). Without it, retrieval reports `not_configured`.
- `GLM_API_KEY`: enables LLM wording for explanations (Step 8). Without it, deterministic templates are used.
- The LLM only rephrases grounded summaries. Scores and assessments come from the deterministic steps.
