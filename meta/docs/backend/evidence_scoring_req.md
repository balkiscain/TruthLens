---
SECTION_ID: docs.backend.evidence_scoring_req
TYPE: note
---

# Explainable evidence scoring

KIND: spec
IMPL: backend/app/services/evidence_scoring.py
TESTS: backend/tests/test_evidence_scoring.py
TEST_RUN: focused — 14 tests, 0.29s, 14/14 green; full backend — 147 tests, 1.10s, 147/147 green (2026-12-04)

Aggregate Step 6 source assessments into a deterministic, transparent evidence-strength category per claim. A score describes the available evidence, never claim truth or a calibrated probability.

## Requirements

- R1. Given Step 6 `AnalysisResult`, the scorer SHALL preserve upstream claim and evidence objects and emit an immutable result for every claim.
- R2. The scorer SHALL assign one of `strongly_supports`, `tends_to_support`, `mixed_or_conflicting`, `tends_to_contradict`, `strongly_contradicts`, or `insufficient_evidence` using documented deterministic rules.
- R3. The scorer SHALL account for Step 6 assessment, source-content origin, Step 5 lexical relevance, retrieval coverage and safe warnings, and SHALL expose each contribution and exclusion.
- R4. Duplicate canonical URLs and multiple URLs from the same publisher SHALL NOT inflate independent-source counts. Conflicting assessments from one publisher SHALL be reported and abstain from net contribution.
- R5. Search-provider rank, provider score, domain reputation, and publication-date presence SHALL NOT be treated as truth or reliability evidence.
- R6. The signed strength indicator SHALL be reproducible, bounded [-100, 100], and explicitly not a probability, accuracy estimate, or final verdict.
- R7. Snippets SHALL receive a lower contribution cap than fetched text; no retrieved/relevant evidence, failed retrieval, and unsupported-language claims SHALL remain insufficient where evidence is too weak.
- R8. Scoring SHALL be independent of the API, deterministic, CPU-light, dependency-free, and language-neutral over Step 6 structured results.

## Scoring rules

For each Step 6 `supports`/`contradicts` result with usable content and relevance `r >= 0.15`, clamp `r` to [0,1] and calculate `weight = origin_factor * (0.5 + 0.5*r)`. `origin_factor` is 1.0 for fetched page text and 0.35 for a snippet. Step 6 currently marks snippet-only evidence insufficient, so snippets cannot independently be upgraded by Step 7. Each canonical URL counts once; per publisher domain, retain at most the highest same-direction weight. If that publisher has both directions, exclude its conflicting items from net weights and disclose them. Missing domains share one conservative unknown-publisher bucket.

`support_weight` and `contradict_weight` are sums over independent publisher contributions. `balance = (support - contradict) / (support + contradict)` and `volume = min(1, (support + contradict) / 2)`. The signed indicator is `round(100 * balance * volume)`, bounded to [-100,100]. It is evidence-strength balance, not probability or calibrated confidence. Relevance is Step 5 lexical overlap, not source quality. Provider rank/score, source reputation, dates, and language do not change the formula.

Categories: insufficient when total weight < 0.75 or claim language is unsupported; mixed when each side has at least 0.35; strong support/contradiction only with score magnitude >=70, matching-side weight >=1.50, at least two independent publishers, and complete successful retrieval; tendency when signed score magnitude >=30 otherwise; insufficient below that. Partial/failed retrieval is reported as uncertainty and cannot reach a strong category. Strong categories are evidence summaries, not truth verdicts.

Limitations: publisher independence is approximated by the Step 5 hostname (not corporate ownership); syndicated copies on different hostnames may still be correlated. Lexical relevance is an imperfect signal. Direct-assessment quality is inherited from Step 6, and repeated observations from Step 5 remain visible only through their retained candidate provenance.

## Test cases

- TC1 (R1, R2): no candidates, no attempts, and retrieval failures yield insufficient evidence while preserving claim identity.
- TC2 (R2, R6): single-side support or contradiction follows category thresholds and score boundaries.
- TC3 (R2, R3, R4): balanced support and contradiction is mixed; insufficient assessments do not contribute.
- TC4 (R3, R4, R5): duplicate URLs, same-publisher pages, and repeated observations do not create independent agreement.
- TC5 (R3, R7): snippet-only evidence is capped; fetched text carries more weight; provider ranking/reputation/date does not.
- TC6 (R3, R8): relevance, missing provenance/metadata, and partial/failed retrieval are transparent and deterministic.
- TC7 (R1, R8): EN/FR/MSA and mixed-language claims are aggregated without translation or language-specific scoring.
