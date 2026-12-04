---
SECTION_ID: docs.backend.context_req
TYPE: note
---

# Multilingual entity and context extraction

KIND: spec
IMPL: backend/app/services/entity_context.py, backend/app/services/entity_context_rules.py
TESTS: backend/tests/test_entity_context.py
TEST_RUN: 12 tests, 12/12 green in the 1.53s full backend suite (2026-12-04)

## Requirements
- R1. THE service SHALL consume Step 3 claims or results and return immutable annotations backed by exact half-open offsets in `normalized_text`, without rewriting input or modifying the API.
- R2. THE service SHALL extract identifiable names, dates, relative time, and quantities for EN/FR/MSA, preserving surface forms; uncertain normalizations and names SHALL remain unknown or flagged.
- R3. THE service SHALL annotate simple supported relationships and qualifiers without resolving ambiguous antecedents or transferring context between claims.
- R4. THE service SHALL enrich mixed documents per claim, explicitly flag unsupported claims, and annotate directly supplied mixed claims conservatively without applying a fallback language to inseparable text. Step 3 skips SHALL remain intact.

## Test cases
- TC1 (R1, R2, R3): Hand-labeled multilingual names, quantities, dates and scoped relationships, including Unicode offsets.
- TC2 (R2, R3): Ambiguous names, currencies and dates; unresolved references and missing context.
- TC3 (R1, R4): Mixed documents and mixed claims, clause boundaries, unsupported inputs and immutable output.

Use `enrich_claims(extract_claims(preprocess_text(raw)))` or `enrich_claim(claim)`. Relation roles are heuristic readings of explicit text, not verified facts. Claim-wide dates and geography are not automatically attached to every relation. Date resolution is calendar-only for supported explicit dates; relative expressions are not anchored to the machine clock. The small name lexicon, title rules and action patterns intentionally abstain outside their coverage.
