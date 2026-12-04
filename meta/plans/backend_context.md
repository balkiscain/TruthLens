---
SECTION_ID: plans.backend_context
TYPE: note
---

# Step 4 — Entity and context extraction

SPEC: docs.backend.backend_board#context
NOTES: docs.backend.context_req

- [x] Inspect Step 3, preprocessing, tests, and Git state.
- [x] Implement immutable span-backed enrichment, language routing and conservative context rules.
- [x] Validate hand-labeled fixtures, full backend suite and CPU benchmark.
- [x] Record results and lint the Spec Map without changing the API or Step 3.

2026-12-04: 51 passed (12 new), 1 existing warning, 1.53 s. Log: `.temp/test_logs/step4-full.log`.
Windows AMD64 / Python 3.11.8: Step 4 only, mixed 10,000 characters / 210 accepted claims, median 24.583 ms, p95 46.372 ms, peak traced Python allocations 431.8 KiB (not process RSS). Import after Steps 2/3: 40.729 ms. Reproduce from `backend/` with `python -m tests.benchmark_entity_context`.
