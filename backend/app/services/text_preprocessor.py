"""Text preprocessing for the analyze pipeline (Step 2).

Pure standard-library implementation: whitespace normalization, safe text
preservation and a lightweight English/French language detector. No ML or NLP
models are loaded, there are no external calls, and the original text is
never modified.

Example:
    >>> r = preprocess_text("   Scientists   discovered a NEW battery!!!\\n\\nIt lasts 10 years.   ")
    >>> r.normalized_text
    'Scientists discovered a NEW battery!!!\\n\\nIt lasts 10 years.'

``detected_language`` is "en" / "fr" or None when the signal is unreliable;
``language_confidence`` is set only when a language was detected.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

__all__ = [
    "PreprocessingResult",
    "detect_language",
    "normalize_whitespace",
    "preprocess_text",
]


@dataclass(frozen=True)
class PreprocessingResult:
    """Structured result of preprocessing one submitted text."""

    original_text: str
    normalized_text: str
    detected_language: str | None  # "en", "fr" or None (unknown)
    language_confidence: float | None  # 0..1, set only when a language was detected


# ---------------------------------------------------------------------------
# Whitespace normalization (non-destructive)
# ---------------------------------------------------------------------------

# Non-breaking space variants -> regular space (layout hint, not content).
_NBSP_CHARS = "\u00a0\u2007\u202f"
# Invisible junk with no meaning: zero-width space and byte-order mark.
_INVISIBLE_CHARS = "\u200b\ufeff"
# C0 control characters except \t (\x09) and \n (\x0a): replaced by a space.
_CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")

_SPACE_RUN_RE = re.compile(r"[ \t]+")
_SPACE_BEFORE_NEWLINE_RE = re.compile(r"[ \t]+\n")
_SPACE_AFTER_NEWLINE_RE = re.compile(r"\n[ \t]+")
_BLANK_LINE_RUN_RE = re.compile(r"\n{3,}")


def normalize_whitespace(text: str) -> str:
    """Collapse messy whitespace while preserving structure and content.

    - CRLF/CR become LF; tabs and space runs collapse to a single space.
    - Whitespace around line breaks is removed.
    - 3+ consecutive newlines collapse to exactly one blank line ("\\n\\n"),
      so paragraph boundaries survive; single line breaks are kept.
    - Unicode is NFC-composed (accents stay accents, never transliterated).

    The function never removes words, punctuation or visible characters.
    """
    cleaned = unicodedata.normalize("NFC", text)
    cleaned = cleaned.replace("\r\n", "\n").replace("\r", "\n")
    for char in _NBSP_CHARS:
        cleaned = cleaned.replace(char, " ")
    for char in _INVISIBLE_CHARS:
        cleaned = cleaned.replace(char, "")
    cleaned = _CONTROL_RE.sub(" ", cleaned)
    cleaned = _SPACE_BEFORE_NEWLINE_RE.sub("\n", cleaned)
    cleaned = _SPACE_AFTER_NEWLINE_RE.sub("\n", cleaned)
    cleaned = _SPACE_RUN_RE.sub(" ", cleaned)
    cleaned = _BLANK_LINE_RUN_RE.sub("\n\n", cleaned)
    return cleaned.strip()


# ---------------------------------------------------------------------------
# Language detection: lightweight EN/FR heuristic (no models, no dependency)
# ---------------------------------------------------------------------------

# Frequent, fairly distinctive function words per language (lowercase).
_EN_MARKERS = frozenset("""
    the of to and in is are was were be been being it its this that these those
    for on at by with from as or but not has have had will would can could
    should may might must do does did done there here what which who whom whose
    when where why how all any some no more most other such only about after
    before between if then than so very just also we you they he she his her
    their our your my him them us an am into over under again once out up down
    off above below each few both own same too now
""".split())

_FR_MARKERS = frozenset("""
    le la les un une des du de et est sont dans pour avec sur sous que qui quoi
    dont où mais moins pas ne leur leurs nous vous se sa son ses ce cet cette
    ces aux au en il elle ils elles je tu moi toi lui était étaient ont été
    comme aussi tout tous très bien ici quand comment pourquoi alors donc entre
    chez sans avant après pendant encore déjà toujours jamais souvent peut être
    l d j qu te
""".split())

# Accented Latin letters are a strong extra French signal (rare in English).
_FRENCH_ACCENT_CHARS = "àâäçéèêëîïôöùûüÿœæÀÂÄÇÉÈÊËÎÏÔÖÙÛÜŸŒÆ"

# Letter runs in any script (Unicode-aware; digits and underscores excluded).
_WORD_RE = re.compile(r"[^\W\d_]+")

_MIN_WORD_TOKENS = 3               # below this: too short to judge -> unknown
_MIN_SHARE = 0.7                   # winner needs >= 70% of all matched evidence
_MIN_TOKENS_FOR_SINGLE_MATCH = 5   # a lone marker match needs a longer text
_MAX_ACCENT_BONUS = 3


def detect_language(text: str) -> tuple[str | None, float]:
    """Guess the language of ``text``; returns ``(code, confidence)``.

    Returns ``(None, 0.0)`` instead of guessing when the text is very short,
    carries no usable signal, mixes languages, or is not English/French.
    Confidence combines the winner's share of matched evidence with the amount
    of evidence found (more matched markers -> more confidence).
    """
    tokens = [match.group(0).lower() for match in _WORD_RE.finditer(text)]
    if len(tokens) < _MIN_WORD_TOKENS:
        return None, 0.0

    english = sum(1 for token in tokens if token in _EN_MARKERS)
    french = sum(1 for token in tokens if token in _FR_MARKERS)
    french += min(sum(text.count(ch) for ch in _FRENCH_ACCENT_CHARS), _MAX_ACCENT_BONUS)

    total = english + french
    if total == 0:
        return None, 0.0

    winner, loser = max(english, french), min(english, french)
    share = winner / total
    if share < _MIN_SHARE:
        return None, 0.0
    if winner < 2 and len(tokens) < _MIN_TOKENS_FOR_SINGLE_MATCH:
        return None, 0.0

    confidence = share * min(1.0, 0.5 + 0.25 * winner)
    return ("fr" if french > english else "en"), round(confidence, 2)


def preprocess_text(text: str) -> PreprocessingResult:
    """Preprocess one submitted claim text (see the module docstring).

    Raises TypeError for non-string input; empty/whitespace-only text is safe
    and yields an empty normalized text with unknown language.
    """
    if not isinstance(text, str):
        raise TypeError("text must be a string")
    normalized = normalize_whitespace(text)
    language, confidence = detect_language(normalized)
    return PreprocessingResult(
        original_text=text,
        normalized_text=normalized,
        detected_language=language,
        language_confidence=confidence if language else None,
    )
