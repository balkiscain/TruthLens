"""Unit tests for the Step 2 preprocessing service (Spec Map: docs.backend.preprocessing_req)."""

from app.services.text_preprocessor import (
    PreprocessingResult,
    detect_language,
    normalize_whitespace,
    preprocess_text,
)


# preprocessing_req TC1 (R1, R2): the Step 2 example
def test_tc1_example_from_spec() -> None:
    raw = "   Scientists   discovered a NEW battery!!!\n\nIt lasts 10 years.   "
    result = preprocess_text(raw)
    assert isinstance(result, PreprocessingResult)
    assert result.original_text == raw
    assert result.normalized_text == (
        "Scientists discovered a NEW battery!!!\n\nIt lasts 10 years."
    )


# TC2 (R1): repeated spaces and tabs collapse
def test_tc2_collapses_spaces_and_tabs() -> None:
    assert normalize_whitespace("a\t\tb  c   d") == "a b c d"
    assert normalize_whitespace("  leading and trailing  ") == "leading and trailing"


# TC3 (R1): blank lines collapse, paragraphs and single line breaks kept
def test_tc3_collapses_blank_lines_keeps_paragraphs() -> None:
    assert normalize_whitespace("a\n\n\n\n\nb") == "a\n\nb"
    assert normalize_whitespace("first line\nsecond line") == "first line\nsecond line"
    assert normalize_whitespace("keep  \n  structure") == "keep\nstructure"


# TC4 (R2): punctuation preserved exactly
def test_tc4_preserves_punctuation() -> None:
    raw = "Hello, world! Really... (yes) — right?"
    result = preprocess_text(f"  {raw}  ")
    assert result.normalized_text == raw


# TC5 (R2): numbers, dates and percentages preserved
def test_tc5_preserves_numbers_dates_percentages() -> None:
    raw = "In 2024, sales rose by 50% to 1,234 units (see 2024-01-15); battery lasts 10 years."
    result = preprocess_text(raw)
    assert result.normalized_text == raw
    assert result.original_text == raw


# TC6 (R2): French accents, symbols and emoji survive; NBSP becomes a space
def test_tc6_preserves_unicode_and_accents() -> None:
    raw = "À côté du café, déjà vu — naïve résumé 😀 50 %"
    result = preprocess_text(raw)
    assert result.normalized_text == raw
    assert normalize_whitespace("entre\u00a0mots") == "entre mots"


# TC7 (R3): empty input is safe
def test_tc7_empty_input_is_safe() -> None:
    result = preprocess_text("")
    assert result.original_text == ""
    assert result.normalized_text == ""
    assert result.detected_language is None
    assert result.language_confidence is None
    assert detect_language("") == (None, 0.0)


# TC8 (R3): whitespace-only + unusual Unicode, handled without visible loss
def test_tc8_whitespace_only_and_unusual_unicode() -> None:
    result = preprocess_text(" \u200b \t \n \u00a0 \n\n  ")
    assert result.normalized_text == ""
    assert result.detected_language is None
    assert result.language_confidence is None
    assert normalize_whitespace("abc\u200b def \u00a0 ghi\x01jkl") == "abc def ghi jkl"


# TC9 (R4): unreliable text -> unknown language, never a guess
def test_tc9_unreliable_text_returns_unknown_language() -> None:
    for text in ("Battery.", "Hi! :)", "42?", "The battery et le chat", "Это короткий тест"):
        assert detect_language(text) == (None, 0.0), text
        result = preprocess_text(text)
        assert result.detected_language is None
        assert result.language_confidence is None


# TC10 (R4): clear English and French examples are detected
def test_tc10_english_and_french_detected() -> None:
    en = preprocess_text("The new battery was tested in 2024 and it lasts 10 years.")
    assert en.detected_language == "en"
    assert en.language_confidence is not None and en.language_confidence >= 0.7

    fr = preprocess_text("Les scientifiques ont découvert une batterie qui dure dix ans.")
    assert fr.detected_language == "fr"
    assert fr.language_confidence is not None and fr.language_confidence >= 0.7
