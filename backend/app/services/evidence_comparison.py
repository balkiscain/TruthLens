"""Deterministic, narrow comparisons; no semantic entailment or truth scoring."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from typing import Literal

from app.services.claim_language import SUPPORTED, identify
from app.services.entity_context import ClaimContext, Span

Assessment = Literal['supports', 'contradicts', 'insufficient']


@dataclass(frozen=True)
class Comparison:
    assessment: Assessment
    reason: str
    excerpts: tuple[Span, ...] = ()  # offsets into the supplied evidence text, not the claim
    passage_language: str | None = None


_MARKS = re.compile(r'[\u0640\u064b-\u0652\u0670]')
_SENTENCES = re.compile(r'\S.*?(?:[.!?؟۔]+(?=\s|$)|$)')
_PERIOD = '.۔'
# Do not turn a quoted, hypothetical, relative or qualified report into an assertion.
_SCOPE = {
    'en': r"if|unless|although|perhaps|possibly|alleg\w*|claim(?:s|ed)?|reportedly|according to|said|says|suggest\w*|may|might|could|would|rumou?rs?|yesterday|today|tomorrow|last (?:year|month|week)",
    'fr': r"si|selon|d’après|d'après|aurait|auraient|peut-être|pourrait|prétend\w*|allég\w*|dit|rumeur\w*|hier|aujourd’hui|demain|dernier(?:s|e|es)?",
    'ar': r"إذا|اذا|لو|ربما|قد|يقال|قيل|قال|قالت|حسب|وفق\w*|زعم\w*|ادع\w*|إشاع\w*|أمس|امس|اليوم|غدا",
}
_SCOPE = {lang: re.compile(rf'\b(?:{pattern})\b', re.IGNORECASE) for lang, pattern in _SCOPE.items()}
_COORDINATION = {'en': r'and|or|but', 'fr': r'et|ou|mais', 'ar': r'لكن|أو|او'}
_COORDINATION = {lang: re.compile(rf'\b(?:{pattern})\b', re.IGNORECASE)
                 for lang, pattern in _COORDINATION.items()}
_QUOTED = re.compile(r'["«»“”„‟‘’]|(?:^|\s)[\'`]|[\'`](?:$|\s)')
_UNCERTAIN = {'needs_review', 'ambiguous_reference', 'unresolved_reference', 'mixed_language_partial',
              'unsupported_language'}
_SLOTS = {'date', 'year', 'time_period', 'number', 'percentage', 'money', 'measurement', 'duration'}
_TEMPORAL = {'date', 'year', 'time_period'}
_NEGATION = {
    'en': re.compile(r'\b(is|are|was|were|can)\b'),
    'fr': re.compile(r'\b(est|sont|était|étaient|sera|seront)\b'),
    'ar': re.compile(r'\b(يغلي|يتجمد|تتجمد|يدوم|تدوم|يحتوي|تحتوي|يعمل|تعمل)\b'),
}
_ALREADY_NEGATIVE = re.compile(r'\b(?:not|no|never|pas|jamais|aucun\w*|لا|لم|لن|ليس\w*)\b', re.I)


def _key(text: str, lang: str) -> str:
    value = unicodedata.normalize('NFC', text)
    if lang == 'ar':
        value = _MARKS.sub('', value).strip('\u200e\u200f ')
    value = ''.join(str(unicodedata.decimal(char)) if char.isdecimal() else char for char in value)
    # Keep internal case, punctuation, units and all words significant.
    value = ' '.join(value.split()).rstrip(_PERIOD).rstrip()
    return value[:1].lower() + value[1:]


def _unsafe(text: str, language: str) -> bool:
    # A curly apostrophe between letters is not a quotation mark.
    unquoted = re.sub(r'(?<=\w)’(?=\w)', "'", text)
    return bool(_QUOTED.search(unquoted) or _SCOPE[language].search(text)
                or _COORDINATION[language].search(text) or any(char in text for char in ':;؛()[]…!?؟'))


def _denial(key: str, context: ClaimContext) -> str | None:
    lang = context.claim.language
    if context.qualifiers or _ALREADY_NEGATIVE.search(key):
        return None
    verbs = list(_NEGATION[lang].finditer(key))
    if len(verbs) != 1:
        return None
    verb = verbs[0]
    if not 0 < verb.start() < verb.end() < len(key):
        return None
    replacement = {'en': verb[0] + ' not', 'fr': 'n’' + verb[0] + ' pas' if verb[0][0] in 'eé' else
                   'ne ' + verb[0] + ' pas', 'ar': 'لا ' + verb[0]}[lang]
    return key[:verb.start()] + replacement + key[verb.end():]


def _variants(context: ClaimContext) -> tuple[tuple[re.Pattern[str], str], ...]:
    """Match one changed explicit slot, without assuming its event is the same."""
    claim = context.claim
    output = []
    for annotation in context.annotations:
        span = annotation.span
        start, end = span.char_start - claim.char_start, span.char_end - claim.char_start
        if (annotation.kind not in _SLOTS or not 0 <= start < end <= len(claim.text)
                or claim.text[start:end] != span.text):
            continue
        marked = _key(claim.text[:start] + '\x00' + claim.text[end:], claim.language)
        prefix, _, suffix = marked.partition('\x00')
        if not prefix:
            continue
        pattern = re.compile(re.escape(prefix) + r'[^\n]{0,47}\d[^\n]{0,47}' + re.escape(suffix))
        output.append((pattern, 'different_temporal_detail' if annotation.kind in _TEMPORAL
                       else 'different_quantity_or_unit'))
    return tuple(output)


def compare(context: ClaimContext, text: str) -> Comparison:
    claim = context.claim
    lang = claim.language
    if lang not in SUPPORTED:
        return Comparison('insufficient', 'unsupported_claim_language')
    if (claim.reference or _UNCERTAIN.intersection((*claim.flags, *context.flags))
            or any(item.flags for item in context.annotations) or _unsafe(_key(claim.text, lang), lang)):
        return Comparison('insufficient', 'ambiguous_claim_context')
    key = _key(claim.text, lang)
    if not key:
        return Comparison('insufficient', 'ambiguous_claim_context')
    denial = _denial(key, context)
    variants = _variants(context)
    support = contradiction = changed = None
    # Scan all bounded source text, not just the first apparent match.
    position = 0
    lines = text.splitlines(keepends=True)
    framed = False
    for line in lines:
        previous_frame = framed
        if line.strip():
            framed = line.rstrip().endswith(':') or bool(_SCOPE[lang].search(line))
        if len(line) <= 4096 and not previous_frame and not _unsafe(_key(line, lang), lang):
            # A line without a full stop is not eligible (e.g. a clipped fragment or a heading).
            for match in _SENTENCES.finditer(line.rstrip()):
                passage = match[0]
                if not passage.endswith(tuple(_PERIOD)) or passage.endswith('..'):
                    continue
                value = _key(passage, lang)
                excerpt = Span(passage, position + match.start(), position + match.end())
                if value == key:
                    support = support or excerpt
                elif denial and value.replace("'", '’') == denial.replace("'", '’'):
                    contradiction = contradiction or excerpt
                elif not changed:
                    for pattern, reason in variants:
                        if pattern.fullmatch(value):
                            changed = (excerpt, reason)
                            break
        position += len(line)
    if support and contradiction:
        return Comparison('insufficient', 'conflicting_passages', (support, contradiction), lang)
    if changed:
        excerpt, reason = changed
        if support or contradiction:
            return Comparison('insufficient', 'conflicting_details', (support or contradiction, excerpt), lang)
        return Comparison('insufficient', reason, (excerpt,), lang)
    if support:
        return Comparison('supports', 'direct_matching_statement', (support,), lang)
    if contradiction:
        return Comparison('contradicts', 'direct_explicit_denial', (contradiction,), lang)
    # A small beginning/end sample provides a diagnostic, not a page-wide language claim.
    source_languages = {code for line in (*lines[:8], *lines[-8:])
                        if (code := identify(line[:512])) is not None}
    if source_languages and lang not in source_languages:
        detected = next(iter(source_languages)) if len(source_languages) == 1 else 'mixed'
        return Comparison('insufficient', 'unsupported_or_uncertain_language_pair', passage_language=detected)
    return Comparison('insufficient', 'no_direct_statement')
