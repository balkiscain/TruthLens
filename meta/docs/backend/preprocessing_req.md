---
SECTION_ID: docs.backend.preprocessing_req
TYPE: note
---

# Text preprocessing service

KIND: spec
IMPL: backend/app/services/text_preprocessor.py
TESTS: backend/tests/test_text_preprocessor.py
TEST_RUN: 10 tests (min), ~0.5s, 10/10 green; full suite 16/16 (2026-12-03)

Step 2: pure-stdlib preprocessing for the analyze pipeline - whitespace normalization, safe text preservation and lightweight EN/FR language detection. No ML/NLP models, no external calls; the original text is never modified.

## Requirements

- R1. WHEN text contains repeated spaces, tabs, trailing line whitespace or 3+ consecutive newlines THE service SHALL collapse them (single space / single blank line) while preserving paragraph boundaries (\n\n) and single line breaks.
- R2. THE service SHALL always return the original text verbatim and SHALL NOT alter punctuation, numbers, dates, percentages, capitalization or Unicode/accented characters, and SHALL NOT remove or rewrite words.
- R3. IF text is empty, whitespace-only or contains unusual Unicode (NBSP, zero-width, control chars) THEN THE service SHALL return safely without raising and without losing visible characters.
- R4. WHEN the text carries a reliable English or French signal THE service SHALL return "en" or "fr" with a confidence value; OTHERWISE (very short, mixed or non-EN/FR text) THE service SHALL return unknown instead of guessing.

## Test cases

- TC1 (R1): preprocess the Step 2 example (messy spaces + blank line); normalized text matches the expected output and the original is preserved verbatim.
- TC2 (R1): repeated spaces and tabs collapse to single spaces.
- TC3 (R1): 3+ blank lines collapse to one blank line; single line breaks are kept.
- TC4 (R2): punctuation is preserved exactly.
- TC5 (R2): numbers, dates and percentages are preserved.
- TC6 (R2): French accents, symbols and emoji survive; NBSP becomes a regular space.
- TC7 (R3): empty string returns empty normalized text, unknown language, no exception.
- TC8 (R3): whitespace-only text plus zero-width/control/NBSP junk is handled safely without losing visible characters.
- TC9 (R4): very short or ambiguous text ("Battery.", "Hi! :)", mixed EN/FR, Cyrillic) yields unknown language.
- TC10 (R4): clear English sentence detected as "en" and clear French sentence as "fr", confidence >= 0.7.
