---
SECTION_ID: docs.backend.analyze_req
TYPE: note
---

# Analyze endpoint (placeholder)

KIND: spec
IMPL: backend/app/api/routes.py, backend/app/schemas/analysis_schema.py
TESTS: backend/tests/test_api.py
TEST_RUN: 6 tests (min), ~0.8s, 6/6 green (2026-12-03)

Step 1 foundation: input validation only. No fact-checking, ML or NLP yet; the response is a clearly marked placeholder.

## Requirements

- R1. WHEN a client sends POST /api/analyze with valid non-empty text THE backend SHALL return HTTP 200 with a clearly marked placeholder response (no fact-checking is performed).
- R2. WHEN the text is empty or whitespace-only THE backend SHALL reject it with HTTP 422 and a meaningful error message.
- R3. WHEN the text length exceeds the configured maximum THE backend SHALL reject it with HTTP 422 and a message naming the limit.

## Test cases

- TC1 (R1): POST valid text, expect HTTP 200, status "placeholder", text_length echoed.
- TC2 (R2): POST {"text": ""}, expect HTTP 422.
- TC3 (R2): POST whitespace-only text, expect HTTP 422.
- TC4 (R3): POST text longer than the configured max, expect HTTP 422 mentioning the limit.
