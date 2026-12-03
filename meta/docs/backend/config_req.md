---
SECTION_ID: docs.backend.config_req
TYPE: note
---

# Configuration & CORS

KIND: spec
IMPL: backend/app/config.py, backend/app/main.py
TESTS: backend/tests/test_api.py
TEST_RUN: 6 tests (min), ~0.8s, 6/6 green (2026-12-03)

Env-based settings with code defaults; no secrets in the repo (.env git-ignored, .env.example provided).

## Requirements

- R1. THE backend SHALL read configuration from environment variables with defaults in code (max text length, CORS origins).
- R2. THE backend SHALL enable CORS for the configured origins so the React frontend can call the API.

## Test cases

- TC1 (R1): test_analyze_rejects_text_over_max_length overrides the configured max via monkeypatch, expect HTTP 422 (proves the limit is configurable).
- TC2 (R2): GET /api/health with Origin header of an allowed origin, expect response echoes it in Access-Control-Allow-Origin.
