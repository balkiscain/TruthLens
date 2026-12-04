---
SECTION_ID: plans.backend_evidence_scoring
TYPE: note
---

# Step 7 — Explainable evidence scoring

SPEC: docs.backend.backend_board#scoring
NOTES: docs.backend.evidence_scoring_req

- [x] Verify Step 3–6 input contracts, existing tests and working-tree changes.
- [x] Register scoring requirements and test cases in the Spec Map.
- [x] Implement immutable per-claim scores, domain deduplication, thresholds and reason contributions.
- [x] Add deterministic tests for categories, source independence, coverage and limits.
- [x] Run complete backend suite, benchmark scoring, and update Spec Map test record.

2026-12-04: 147 backend tests passed (14 Step 7 tests), 1.10 s; one pre-existing Starlette/httpx deprecation warning. Focused scoring tests: 14 passed in 0.29 s. Full log: `.temp/test_logs/step7-full.log`.

Windows / Python 3.11.8, scorer-only microbenchmark (1,000 iterations; 1 claim, 3 candidates): 0.5193 ms median, 0.9859 ms p95, 187.7 KiB peak traced Python allocations (not process RSS). Reproduce from `backend/` with `python -m tests.benchmark_evidence_scoring`.

Spec Map lint: 0 errors, 0 warnings (`python .temp/spec_map_lint.py meta/docs` from the project root).
