---
SECTION_ID: docs.backend.health_req
TYPE: note
---

# Health endpoint

KIND: spec
IMPL: backend/app/api/routes.py
TESTS: backend/tests/test_api.py
TEST_RUN: 6 tests (min), ~0.8s, 6/6 green (2026-12-03)

Step 1 foundation: lets the frontend and monitoring verify the backend is up.

## Requirements

- R1. WHEN a client sends GET /api/health THE backend SHALL return HTTP 200 with JSON containing status "ok", the service name and version.

## Test cases

- TC1 (R1): GET /api/health, expect HTTP 200 and body.status == "ok".
