---
SECTION_ID: plans.backend_evidence
TYPE: note
---

# Step 5 — Evidence retrieval

SPEC: docs.backend.backend_board#evidence
NOTES: docs.backend.evidence_req

- [x] Inspect existing contracts, repository state, and search API documentation.
- [x] Build multilingual queries, provider adapter, and traceable ranking.
- [x] Validate offline regressions, full suite, local benchmark, and Spec Map.

2026-12-04: 77 passed (26 new), 1 existing warning, 1.28 s. Log: `.temp/test_logs/step5-full.log`.
Windows AMD64 / Python 3.11.8, three EN/FR/MSA claims, six mock searches, five hits each: query generation 0.0391 ms median / 0.1258 ms p95; fake-provider calls alone 0.0029 ms / 0.0034 ms; full local Step 5 1.7560 ms / 4.0877 ms. No live network call or configured key. Reproduce from `backend/` with `python -m tests.benchmark_evidence_retrieval`.

## Hardening follow-up

- [x] Isolate provider exceptions and tighten fragment and date aggregation behavior.
- [x] Add offline regressions and run the full backend suite and Spec Map lint.

2026-12-04: 83 passed (6 hardening regressions), 1 existing warning, 1.46 s. Log: `.temp/test_logs/step5-hardening.log`.
