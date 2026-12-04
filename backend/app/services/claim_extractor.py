"""Extract factual candidates without verifying or rewriting them.

All offsets are half-open Python Unicode character offsets in normalized_text.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, replace
from hashlib import sha256
from typing import Iterator

from app.services.claim_language import ARABIC_NOMINAL_PREDICATES, SUPPORTED, arabic_match_text, identify
from app.services.text_preprocessor import PreprocessingResult


@dataclass(frozen=True)
class Claim:
    """Extraction confidence is a heuristic, never a probability of truth."""

    claim_id: str
    text: str
    source_sentence: str
    char_start: int
    char_end: int
    language: str
    classification: str
    extraction_confidence: float
    reference: str | None = None
    resolved_subject: str | None = None
    resolved_text: str | None = None
    flags: tuple[str, ...] = ()


@dataclass(frozen=True)
class SkippedSegment:
    text: str
    source_sentence: str
    char_start: int
    char_end: int
    language: str | None
    reason: str


@dataclass(frozen=True)
class ExtractionStats:
    sentences: int
    candidates: int
    extracted: int
    skipped: int
    duplicates: int


@dataclass(frozen=True)
class ExtractionResult:
    claims: tuple[Claim, ...]
    skipped: tuple[SkippedSegment, ...]
    document_language: str | None  # existing preprocessing hint, not a routing fallback
    detected_languages: tuple[str, ...]  # segment-level tags, including unsupported tags
    stats: ExtractionStats


@dataclass(frozen=True)
class _Rules:
    predicate: re.Pattern[str]
    opinion: re.Pattern[str]
    vague: re.Pattern[str]
    instruction: re.Pattern[str]
    reference: re.Pattern[str]


def _rules(predicate: str, opinion: str, vague: str, instruction: str, reference: str) -> _Rules:
    return _Rules(*(re.compile(pattern, re.IGNORECASE) for pattern in (
        rf'\b(?:{predicate})\b', rf'\b(?:{opinion})\b', rf'\b(?:{vague})\b',
        rf'^(?:{instruction})\b', rf'^(?:{reference})\b',
    )))


_RULES = {
    'en': _rules(
        r'is|are|was|were|has|have|had|can|will|did|does|do|discovered|developed|built|opened|closed|reported|published|launched|used|rose|fell|increased|decreased|reached|recorded|sold|won|lasts?|boils?|freezes?|orbits?|contains?|weighs?|measures?|takes?|holds?|employs?|produces?|lives?|moved|grows?|causes?',
        r'i (?:think|feel|believe|love|hate|prefer)|in my opinion|best|worst|wonderful|beautiful|terrible',
        r'some people (?:say|believe)|it is said|people say|rumou?rs? (?:say|suggest)|something|at some point|somehow|allegedly|maybe|probably|might|could',
        r'please|do not|don[’\']t|write|open|close|check|tell|send|read|click|show|stop|remember|imagine|if|would|should|why|what|where|who|how|when|is|are|did|does|can',
        r'it|they|he|she|this|that|these|those',
    ),
    'fr': _rules(
        r'est|sont|était|étaient|a|ont|avait|avaient|sera|seront|peut|peuvent|fait|font|augmente|augmentent|baisse|baissent|atteint|atteignent|dure|durent|pèse|pèsent|mesure|mesurent|bout|gèle|contient|contiennent|tourne|tournent|produit|produisent',
        r'je (?:pense|crois|préfère|déteste)|j[’\']aime|à mon avis|meilleur(?:e|s|es)?|pire|magnifique|merveilleux|horrible',
        r'on dit|certains disent|il paraît|quelque chose|un jour ou l[’\']autre|peut-être|probablement|pourrait|pourraient',
        r'veuillez|écrivez|ouvrez|fermez|vérifiez|dites|envoyez|lisez|cliquez|montrez|arrêtez|si|pourquoi|comment|où|quand|est-ce que',
        r'il|elle|ils|elles|ceci|cela|ça',
    ),
    'ar': _rules(
        r'كان[توا]*|ليس[ت]?|بلغ[ت]?|سجل[ت]?|ارتفع[ت]?|انخفض[ت]?|زاد[ت]?|اكتشف(?:ت|وا)?|طور(?:ت|وا)?|افتتح[ت]?|اغلق[ت]?|اعلن[ت]?|نشر[ت]?|وصل[ت]?|باع[ت]?|فاز[ت]?|يدوم|تدوم|يغلي|يتجمد|تتجمد|تدور|يدور|يشحن|تشحن|شحن[ت]?|يحتوي|تحتوي|يقع|تقع|يزن|تزن|يبلغ|تبلغ|يعمل|تعمل|يمكن|ينتج|تنتج|يعتمد|تعتمد',
        r'اعتقد|في رايي|افضل|احب|اكره|الاجمل|الاسوا|رائع[ة]?|جميل[ة]?|سيئ[ة]?',
        r'يقال|قيل|يعتقد البعض|شيء ما|ربما|من المحتمل|في وقت ما',
        r'يرجي|يرجى|اكتب|افتح|اغلق|تحقق|اقرا|اضغط|توقف|اذا|لو|هل|لماذا|كيف|متي|اين',
        r'هو|هي|هم|هن|هذا|هذه|ذلك|تلك',
    ),
}

_TERMINATOR = re.compile(r'\n\n+|[.!?؟…۔]+[»”’\'"\)\]]*')
_ABBREVIATION = re.compile(r'\b(?:mr|mrs|ms|dr|prof|mme|mlle|m|st|etc|vs|e\.g|i\.e|p\.ex|د|أ)$', re.I)
_INITIAL = re.compile(r'(?:\b[A-Z]\.)*[A-Z]$')
_CONNECTOR = re.compile(r'\s*[;؛]\s*|,?\s+\b(?:and|but|et|mais|و|لكن)\b\s+|[،]\s+(?=و\S)', re.I)
_SCOPE = re.compile(r'\b(?:if|unless|because|although|according to|reported that|said that|selon|parce que|bien que|a déclaré que|a indiqué que|اذا|وفق|حسب|لان|رغم|قال|قالت)\b', re.I)
_RELATIVE = re.compile(r'\b(?:who|which|that|qui|que|dont|الذي|التي)\b', re.I)
_WORD = re.compile(r'[^\W_]+')
_QUESTION = re.compile(r'[?؟][»”’\'"\)\]]*$')


def _trim(text: str, start: int, end: int) -> tuple[int, int]:
    while start < end and text[start].isspace():
        start += 1
    while end > start and text[end - 1].isspace():
        end -= 1
    return start, end


def _sentences(text: str) -> Iterator[tuple[int, int]]:
    start = 0
    for mark in _TERMINATOR.finditer(text):
        i, end = mark.span()
        if mark[0] == '.' and i and end < len(text):
            previous, following = text[i - 1], text[end]
            if previous.isdecimal() and following.isdecimal():
                continue
            prefix = text[max(start, i - 16):i]
            if following.isalpha() or (
                following.isspace() and
                (_ABBREVIATION.search(prefix) or _INITIAL.search(prefix))
            ):
                continue
        left, right = _trim(text, start, end)
        if left < right:
            yield left, right
        start = end
    left, right = _trim(text, start, len(text))
    if left < right:
        yield left, right


def _classify(text: str, language: str) -> str:
    rules = _RULES[language]
    matching = arabic_match_text(text) if language == 'ar' else text
    matching = matching.lstrip('«“\"(\u200e\u200f ')
    if _QUESTION.search(matching) or re.match(r'^(?:هل|لماذا|كيف|متي|اين)\b', matching):
        return 'question'
    if rules.instruction.search(matching):
        return 'instruction_or_nonassertion'
    if rules.opinion.search(matching):
        return 'opinion'
    if rules.vague.search(matching):
        return 'vague'
    words = _WORD.findall(matching)
    predicate = rules.predicate.search(matching)
    if predicate and len(words) >= 2:
        if language != 'ar' and (not _WORD.search(matching[:predicate.start()]) or not _WORD.search(matching[predicate.end():])):
            # Some lexical predicates (e.g. 'Water freezes') can end the claim.
            if not predicate.start() or predicate[0].lower() in {'is', 'are', 'was', 'were', 'has', 'have', 'can', 'est', 'sont', 'a', 'ont', 'peut'}:
                return 'non_claim'
        return 'factual'
    if language == 'ar' and len(words) >= 2:
        # Some MSA nominal sentences have no overt copula. Require a noun phrase first.
        if words[0].startswith('ال') and words[0] not in {'التي', 'الذي', 'الذين'}:
            if words[1] in ARABIC_NOMINAL_PREDICATES or (
                len(words) >= 3 and words[1] in {'هو', 'هي', 'هما', 'هم', 'في', 'من'}
            ):
                return 'factual'
    return 'non_claim'


def _segments(text: str, start: int, end: int, language: str | None) -> Iterator[tuple[int, int, str | None]]:
    """Split only explicit coordination with two detectable assertions."""
    sentence = text[start:end]
    if _QUESTION.search(sentence) or _SCOPE.search(arabic_match_text(sentence)):
        yield start, end, language
        return
    # Retain list coordination, multi-clause chains and shared-subject ellipsis intact.
    connectors = list(_CONNECTOR.finditer(sentence))
    if len(connectors) == 1:
        connector = connectors[0]
        left = _trim(text, start, start + connector.start())
        right = _trim(text, start + connector.end(), end)
        parts = [text[a:b] for a, b in (left, right)]
        languages = [identify(part) for part in parts]
        factual = [part_language in SUPPORTED and _classify(part, part_language) == 'factual'
                   for part, part_language in zip(parts, languages)]
        unsupported = [code is not None and code not in SUPPORTED and code != 'mixed'
                       for code in languages]
        separated_foreign_clause = (
            bool(re.search(r'[;؛]', connector[0])) and any(factual) and any(unsupported)
        )
        if (all(factual) or separated_foreign_clause) and not _RELATIVE.search(parts[0]):
            yield *left, languages[0]
            yield *right, languages[1]
            return
    yield start, end, language


def _reference(text: str, language: str) -> str | None:
    leading = text.lstrip('«“\"(\u200e\u200f ')
    if language == 'ar':
        token = re.match(r'[^\s،؛.!?؟]+', leading)
        if token and _RULES[language].reference.fullmatch(arabic_match_text(token[0])):
            return token[0]
        return None
    match = _RULES[language].reference.match(leading)
    return match[0] if match else None


def extract_claims(preprocessed: PreprocessingResult) -> ExtractionResult:
    """Use Step 2 output directly; document language never overrides segment evidence."""
    text = preprocessed.normalized_text
    claims: list[Claim] = []
    skipped: list[SkippedSegment] = []
    seen: set[tuple[str, str | None]] = set()
    variants: dict[tuple[str, tuple[str, ...], int], int] = {}
    languages: set[str] = set()
    sentences = candidates = duplicates = 0
    previous_sentence = None
    for start, end in _sentences(text):
        sentences += 1
        source = text[start:end]
        for left, right, lang in _segments(text, start, end, identify(source)):
            if lang:
                languages.add(lang)
            content = text[left:right]
            if lang not in SUPPORTED:
                reason = 'mixed_language' if lang == 'mixed' else 'unsupported_language' if lang else 'unknown_language'
            else:
                reason = _classify(content, lang)
            if reason != 'factual':
                skipped.append(SkippedSegment(content, source, left, right, lang, reason))
                continue
            candidates += 1
            reference = _reference(content, lang)
            # Identical pronoun text may refer to different subjects in a new context.
            key = (content, (source if left != start else previous_sentence) if reference else None)
            if key in seen:
                duplicates += 1
                skipped.append(SkippedSegment(content, source, left, right, lang, 'exact_duplicate'))
                continue
            seen.add(key)
            claim_id = sha256(f'{left}:{right}:{content}'.encode('utf-8', errors='surrogatepass')).hexdigest()
            flags = ('ambiguous_reference', 'needs_review') if reference else ()
            words = tuple(content.split())
            near = False
            # One differing token at the same position: review only, never merge.
            if 4 <= len(words) <= 24:
                for index in range(len(words)):
                    signature = (lang, words[:index] + words[index + 1:], index)
                    prior = variants.setdefault(signature, len(claims))
                    if prior < len(claims) and claims[prior].text != content:
                        near = True
                        other = claims[prior]
                        if 'possible_duplicate' not in other.flags:
                            claims[prior] = replace(other, flags=other.flags + ('possible_duplicate',))
            if near:
                flags += ('possible_duplicate',)
            claims.append(Claim(claim_id, content, source, left, right, lang, 'factual',
                                0.65 if reference else 0.8, reference, flags=flags))
        previous_sentence = source
    return ExtractionResult(tuple(claims), tuple(skipped), preprocessed.detected_language,
                            tuple(sorted(languages)), ExtractionStats(sentences, candidates, len(claims), len(skipped), duplicates))
