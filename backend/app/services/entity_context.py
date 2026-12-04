"""Span-backed enrichment of Step 3 claims, without verification or rewriting."""

from __future__ import annotations

import re
import unicodedata
from bisect import bisect_left
from dataclasses import dataclass
from datetime import date

from app.services.claim_extractor import Claim, ExtractionResult
from app.services.claim_language import arabic_match_text, identify
from app.services.entity_context_rules import CURRENCIES, DURATION_UNITS, NAMES, RULES, SYMBOLS, UNIT_WORDS, words


@dataclass(frozen=True)
class Span:
    """Exact surface text with half-open Python offsets in normalized_text."""

    text: str
    char_start: int
    char_end: int


@dataclass(frozen=True)
class Annotation:
    span: Span
    kind: str
    value: str | None = None
    unit: str | None = None
    flags: tuple[str, ...] = ()


@dataclass(frozen=True)
class Relation:
    """Heuristic grammatical roles over explicit spans, not a verified fact."""

    action: Span
    subject: Span | None
    object: Span | None
    qualifiers: tuple[Span, ...] = ()


@dataclass(frozen=True)
class ClaimContext:
    claim: Claim
    annotations: tuple[Annotation, ...] = ()
    relations: tuple[Relation, ...] = ()
    qualifiers: tuple[Span, ...] = ()
    flags: tuple[str, ...] = ()


@dataclass(frozen=True)
class ContextResult:
    extraction: ExtractionResult
    claims: tuple[ClaimContext, ...]


def _alternatives(values) -> str:
    return '|'.join(re.escape(value) for value in sorted(values, key=lambda v: (-len(v), v)))


_NAME_KIND = {name: kind for kind, names in NAMES.items() for name in names}
_NAME = words(_alternatives(_NAME_KIND), 0)
_ISO = words(r'(?P<year>\d{4})-(?P<month>\d{2})-(?P<day>\d{2})')
_SLASH_DATE = words(r'\d{1,2}/\d{1,2}/\d{4}')
_YEAR_RANGE = words(r'(?P<first>\d{4})[–-](?P<last>\d{4})')
_REGIONS = re.compile(r'[^;؛]+')
_CLAUSE_PUNCTUATION = re.compile(r'(?<!\d),|,(?!\d)|[،:"«“()]')
_TRIM = ' \t\n\r\u200e\u200f«»“”"()،,۔.!؟?'
_COMPLEX_CLAUSE = words(r'and|but|or|that|who|which|if|unless|when|because|although|according to|et|ou|mais|que|qui|dont|si|selon|parce que|و|او|لكن|اذا|الذي|التي|حسب|وفق|لان')
_SUBJECT_GUARD = {
    'en': re.compile(r'^(?:in|on|at|by|after|before)\b|\b(?:was|were|is|are|be|been|being|will|would|may|might|must|has|have|had|not|did)\b', re.I),
    'fr': re.compile(r'^(?:en|dans|au|à|après|avant)\b|\b(?:est|sont|été|était|étaient)\b', re.I),
    'ar': re.compile(r'^(?:في|خلال|قبل|بعد|منذ)\b'),
}
_TEMPORAL = frozenset({'date', 'year', 'relative_time', 'time_period'})
_DATE_INTRO = {'fr': words(r'le|du|au'), 'ar': words(r'يوم|عام|سنة')}
_INTRANSITIVE = {'increased', 'decreased', 'rose', 'fell', 'boils', 'boil', 'freezes',
                 'freeze', 'bout', 'gèle', 'ont augmenté', 'ont baissé', 'dure', 'يقع', 'تقع', 'يغلي',
                 'يتجمد', 'ارتفع', 'ارتفعت', 'انخفض', 'انخفضت'}
_CURRENCY = _alternatives(CURRENCIES)
_NUMBER = r'[+−-]?\d+(?:[.,٫٬]\d+| +\d{3}(?!\d))*'


def _quantity_pattern(language: str):
    units = {alias: unit for unit, aliases in UNIT_WORDS.get(language, {}).items()
             for alias in aliases.split()}
    unit_patterns = _alternatives(SYMBOLS)
    if units:
        unit_patterns += '|(?i:' + _alternatives(units) + ')'
    small = RULES[language].small_numbers if language in RULES else {}
    # Word numerals require an explicit unit; bare articles like "un" are not quantities.
    word_quantity = (rf'|(?i:(?P<word>{_alternatives(small)})) +(?P<word_unit>{unit_patterns})'
                     if small else '')
    pattern = re.compile(
        rf'(?<![\w/])(?<!\d[.,٫٬–-])(?:(?P<prefix>{_CURRENCY}) *|(?<![$€£¥]))'
        rf'(?:(?P<number>{_NUMBER})(?: *(?P<suffix>{_CURRENCY}|[%٪]|{unit_patterns}))?'
        rf'{word_quantity})(?![\w/]|[.,٫٬]\d)'
    )
    return pattern, units


_QUANTITIES = {lang: _quantity_pattern(lang) for lang in (*RULES, 'mixed')}


@dataclass
class _Source:
    original: str
    offset: int
    text: str
    indices: list[int] | None = None

    @classmethod
    def from_region(cls, original: str, offset: int, language: str) -> _Source:
        if language not in {'ar', 'mixed'} or (matching := arabic_match_text(original)) == original:
            return cls(original, offset, original)
        indices = [i for i, char in enumerate(original) if arabic_match_text(char)]
        # The index of the next surviving character includes trailing Arabic marks.
        indices.append(len(original))
        return cls(original, offset, matching, indices)

    def span(self, start: int, end: int) -> Span:
        if self.indices is not None:
            start, end = self.indices[start], self.indices[end]
        return Span(self.original[start:end], self.offset + start, self.offset + end)

    def local_index(self, absolute_index: int) -> int:
        local = absolute_index - self.offset
        return local if self.indices is None else bisect_left(self.indices, local)

    def phrase(self, start: int, end: int) -> Span | None:
        raw = self.text[start:end]
        trimmed = raw.strip(_TRIM)
        if not trimmed:
            return None
        left = start + len(raw) - len(raw.lstrip(_TRIM))
        return self.span(left, left + len(trimmed))


def _ascii_digits(raw: str) -> str:
    return ''.join(str(unicodedata.decimal(c)) if c.isdecimal() else c for c in raw)


def _numeric_value(raw: str, language: str) -> str | None:
    raw = _ascii_digits(raw).replace('−', '-')
    sign = '-' if raw.startswith('-') else ''
    raw = raw.lstrip('+-')
    decimal = {'en': '.', 'fr': ','}.get(language)
    if '٫' in raw or '٬' in raw:
        decimal = '٫'
    elif language == 'fr' and '.' in raw:
        return None
    elif language in {'ar', 'mixed'}:
        # Without a reliable locale, a single separator followed by three digits is ambiguous.
        if re.fullmatch(r'\d+[.,]\d{3}', raw) or ('.' in raw and ',' in raw):
            return None
        decimal = ',' if ',' in raw else '.'
    integer, separator, fraction = raw.partition(decimal or '.')
    groups = re.split(r'[, .٬]+', integer)
    if not all(group.isascii() and group.isdecimal() for group in groups):
        return None
    if len(groups) > 1 and (not 1 <= len(groups[0]) <= 3 or any(len(g) != 3 for g in groups[1:])):
        return None
    if separator and not (fraction.isascii() and fraction.isdecimal()):
        return None
    return sign + (''.join(groups).lstrip('0') or '0') + ('.' + fraction if separator else '')


def _dates(source: _Source, language: str):
    rules = RULES.get(language)
    patterns = (_ISO,) if rules is None else (_ISO, rules.date)
    for pattern in patterns:
        for match in pattern.finditer(source.text):
            month = match['month']
            month = int(month) if month.isdecimal() else rules.months[month.casefold()]
            try:
                value = date(int(match['year']), month, int(match['day'])).isoformat()
            except ValueError:
                value = None
            yield Annotation(source.span(*match.span()), 'date', value,
                             flags=() if value else ('invalid_date',))
    for match in _SLASH_DATE.finditer(source.text):
        yield Annotation(source.span(*match.span()), 'date', flags=('ambiguous_date_order',))
    if rules:
        for match in rules.relative.finditer(source.text):
            yield Annotation(source.span(*match.span()), 'relative_time', flags=('unresolved_time_anchor',))
        for match in _YEAR_RANGE.finditer(source.text):
            # Only treat a four-digit range as temporal when introduced by a year cue.
            before = source.text[max(0, match.start() - 16):match.start('first')]
            cue = rules.year.search(before + match['first'])
            if cue and cue.end() == len(before) + 4 and 1000 <= int(match['first']) <= int(match['last']) <= 2999:
                yield Annotation(source.span(*match.span()), 'time_period',
                                 _ascii_digits(f"{match['first']}/{match['last']}"))


def _numbers(source: _Source, language: str):
    pattern, unit_words = _QUANTITIES[language]
    rules = RULES.get(language)
    year_spans = {m.span('year') for m in rules.year.finditer(source.text)} if rules else set()
    for match in pattern.finditer(source.text):
        suffix, prefix, word = match['suffix'], match['prefix'], match['word'] if rules else None
        span = source.span(*match.span())
        if word:
            token = match['word_unit']
            value = rules.small_numbers[word.casefold()]
        else:
            token = suffix
            value = _numeric_value(match['number'], language)
        flags = () if value is not None else ('ambiguous_number',)
        if prefix or suffix in CURRENCIES:
            unit = CURRENCIES[prefix or suffix]
            if prefix and suffix and CURRENCIES.get(suffix) != unit:
                unit = None
            yield Annotation(span, 'money', value, unit, flags + (() if unit else ('ambiguous_currency',)))
        elif token in {'%', '٪'}:
            yield Annotation(span, 'percentage', value, '%', flags)
        elif token:
            unit = SYMBOLS.get(token) or unit_words[token.casefold()]
            kind = 'duration' if unit in DURATION_UNITS else 'measurement'
            yield Annotation(span, kind, value, unit, flags)
        elif match.span('number') in year_spans and 1000 <= int(value or 0) <= 2999:
            yield Annotation(span, 'year', value)
        else:
            yield Annotation(span, 'number', value, flags=flags)


def _names(source: _Source, language: str):
    for match in _NAME.finditer(source.text):
        kind = _NAME_KIND[match[0]]
        flags = ('ambiguous_entity_type',) if kind == 'named_entity' else ()
        yield Annotation(source.span(*match.span()), kind, flags=flags)
    rules = RULES.get(language)
    if rules:
        for kind, pattern in (('person', rules.person), ('organization', rules.organization)):
            for match in pattern.finditer(source.text):
                yield Annotation(source.span(*match.span('name')), kind)


def _disjoint(source: _Source, *groups) -> tuple[Annotation, ...]:
    """Dates take precedence over quantities. Within a group prefer longer mentions."""
    used = bytearray(len(source.original))
    output = []
    for group in groups:
        for annotation in sorted(group, key=lambda a: (a.span.char_start, -a.span.char_end,
                                                       a.kind == 'named_entity')):
            start = annotation.span.char_start - source.offset
            end = annotation.span.char_end - source.offset
            if not any(used[start:end]):
                used[start:end] = b'\1' * (end - start)
                output.append(annotation)
    return tuple(sorted(output, key=lambda a: a.span.char_start))


def _relation(source: _Source, language: str, annotations: tuple[Annotation, ...],
              qualifiers: tuple[Span, ...], unresolved: bool) -> Relation | None:
    rules = RULES[language]
    text = source.text
    action = rules.action.search(text)
    if action is None or rules.action.search(text, action.end()):
        return None
    # Avoid guessing grammatical roles in discontinuous, coordinated or quoted syntax.
    if (_COMPLEX_CLAUSE.search(text)
            or _SUBJECT_GUARD[language].search(text[:action.start()].strip(_TRIM))):
        return None
    date_spans = [item.span for item in annotations if item.kind == 'date' and item.value]
    for mark in _CLAUSE_PUNCTUATION.finditer(text):
        start = source.span(*mark.span()).char_start
        if mark[0] != ',' or not any(s.char_start < start < s.char_end for s in date_spans):
            return None
    action_span = source.span(*action.span())
    subject = source.phrase(0, action.start())
    right = action.end()
    if language == 'ar' and subject is None:
        # Verb-first MSA: require a typed name immediately after the verb.
        named = next((a.span for a in annotations if a.kind in {'person', 'organization'}
                      and a.span.char_start >= action_span.char_end
                      and not source.original[action_span.char_end - source.offset:
                                              a.span.char_start - source.offset].strip()), None)
        if named is None:
            return None
        subject = named
        right = source.local_index(named.char_end)
    if subject is None and not unresolved:
        return None
    if subject and any(a.kind in _TEMPORAL and subject.char_start <= a.span.char_start < subject.char_end
                       for a in annotations):
        return None
    if action[0].casefold() in _INTRANSITIVE:
        return Relation(action_span, None if unresolved else subject, None, qualifiers)
    cue_ranges = {(m.start(), m.end()) for m in rules.qualifier.finditer(text, right)}
    boundary = next((m for m in rules.boundary.finditer(text, right)
                     if not any(start <= m.start() < end for start, end in cue_ranges)), None)
    end = boundary.start() if boundary else len(text)
    # A relative date or explicit calendar date is context, not a direct object.
    obj = source.phrase(right, end)
    if obj:
        temporal = next((a for a in annotations if a.kind in _TEMPORAL
                         and obj.char_start <= a.span.char_start < obj.char_end), None)
        if temporal:
            stop = source.local_index(temporal.span.char_start)
            intro_pattern = _DATE_INTRO.get(language)
            if intro_pattern and temporal.kind != 'relative_time':
                intro = next((m for m in intro_pattern.finditer(text, right, stop)
                              if not text[m.end():stop].strip()), None)
                if intro:
                    stop = intro.start()
            obj = source.phrase(right, stop)
    return Relation(action_span, None if unresolved else subject, obj, qualifiers)


def enrich_claim(claim: Claim) -> ClaimContext:
    """Enrich only the claim span, not sibling clauses in its source sentence."""
    if claim.language not in RULES and claim.language != 'mixed':
        return ClaimContext(claim, flags=('unsupported_language',))
    annotations, relations, qualifiers = [], [], []
    unresolved = bool(claim.reference and not claim.resolved_subject) or 'ambiguous_reference' in claim.flags
    flags = ['unresolved_reference'] if unresolved else []
    regions = list(_REGIONS.finditer(claim.text))
    for region in regions:
        language = claim.language
        if language == 'mixed':
            detected = identify(region[0]) if len(regions) > 1 else None
            if detected in RULES:
                language = detected
            elif detected not in {None, 'mixed'}:
                flags.append('unsupported_language')
                continue
            else:
                flags.append('mixed_language_partial')
        source = _Source.from_region(region[0], claim.char_start + region.start(), language)
        found = _disjoint(source, _dates(source, language), _numbers(source, language), _names(source, language))
        annotations.extend(found)
        if language in RULES:
            cues = tuple(source.span(*m.span()) for m in RULES[language].qualifier.finditer(source.text))
            qualifiers.extend(cues)
            relation = _relation(source, language, found, cues, unresolved)
            if relation:
                relations.append(relation)
    return ClaimContext(claim, tuple(annotations), tuple(relations), tuple(qualifiers), tuple(dict.fromkeys(flags)))


def enrich_claims(extraction: ExtractionResult) -> ContextResult:
    """Preserve Step 3 metadata and skips; enrich accepted claims in order."""
    return ContextResult(extraction, tuple(enrich_claim(claim) for claim in extraction.claims))
