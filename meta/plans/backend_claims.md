---
SECTION_ID: plans.backend_claims
TYPE: note
---

# Step 3 — Multilingual claim extraction

SPEC: docs.backend.backend_board
NOTES: docs.backend.claims_req

- [x] Verify Git, preprocessing interface and API boundary.
- [x] Add sentence-level identification and EN/FR/MSA rule packs together.
- [x] Implement span-preserving extraction, annotations and exact deduplication.
- [x] Run reviewed fixtures, full backend suite and CPU benchmark.
- [x] Record results; leave the API and Step 4 untouched.

2026-12-04: 39 passed (23 new, 16 existing), 1 existing warning, 2.68 s. Log: `.temp/test_logs/step3-full.log`.
Windows AMD64 / Python 3.11.8: 10,000-character mixed extraction median 23.555 ms, p95 33.763 ms, peak traced Python allocation 190.8 KiB (not process RSS). Cold import 70.914 ms; no model. Reproduce from `backend/` using `python -m tests.benchmark_claim_extractor`.
