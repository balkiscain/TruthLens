"""Conservative language routing for claim extraction, not general-purpose LID."""

import re
import unicodedata

from app.services.text_preprocessor import detect_language

SUPPORTED = frozenset({'en', 'fr', 'ar'})
_WORD = re.compile(r'[^\W\d_]+')
_ARABIC_MARKS = re.compile(r'[\u0610-\u061a\u0640\u064b-\u065f\u0670\u06d6-\u06ed]')
_ARABIC_LETTERS = str.maketrans('أإآٱى', 'ااااي')
_MARKERS = {
    'en': set('the is are was were this these of and with to from it they can has have water discovered charge built opened rises reported why please'.split()),
    'fr': set('le les une des du est sont était étaient dans pour avec que qui nous vous elle ils elles ont été découvert construit ouvert bout ventes veuillez pourquoi'.split()),
    'es': set('el los las una del está están fueron nosotros ellos según que descubrieron ventas aumentaron'.split()),
    'de': set('der die das ein eine ist sind und wurde wurden nicht mit hat wasser'.split()),
    'pt': set('uma dos das são não foi foram você eles descobriu'.split()),
    'fa': set('است هستند بود برای یک این های دانشگاه آب نیست سال تهران'.split()),
    'ur': set('ہے ہیں تھا تھی میں کے کی اور ایک نہیں پانی سال'.split()),
}
ARABIC_NOMINAL_PREDICATES = frozenset('كروي كروية سائل سائلة صلب صلبة غاز معدن عاصمة'.split())
_ARABIC = set('في من علي الي عن هو هي هم هذا هذه ذلك التي الذي كان كانت يكون يمكن ان لا لم اكتشف اكتشفوا طور طورت افتتح افتتحت ارتفع ارتفعت بلغت سجل سجلت يغلي تدور تدوم شحن نشر نشرت يقع تقع لماذا هل توقف اكتب يعتقد قيل يقال'.split()) | ARABIC_NOMINAL_PREDICATES
_FOREIGN_SCRIPTS = {
    'CYRILLIC': 'und-Cyrl', 'GREEK': 'el', 'HEBREW': 'und-Hebr',
    'DEVANAGARI': 'und-Deva', 'HANGUL': 'ko', 'CJK': 'und-Hani',
    'HIRAGANA': 'ja', 'KATAKANA': 'ja', 'THAI': 'th',
}


def arabic_match_text(text: str) -> str:
    """Normalize an internal matching copy, never the span returned to callers."""
    return _ARABIC_MARKS.sub('', text).translate(_ARABIC_LETTERS)


def identify(text: str) -> str | None:
    """Return a language/script tag, 'mixed', or None when evidence is weak."""
    scripts: set[str] = set()
    for char in text:
        if char.isalpha():
            scripts.add(unicodedata.name(char, '').partition(' ')[0])
    if not scripts:
        return None
    foreign = {_FOREIGN_SCRIPTS.get(script, 'und-Zyyy') for script in scripts - {'ARABIC', 'LATIN'}}
    if foreign:
        if 'ja' in foreign:
            foreign.discard('und-Hani')
        return next(iter(foreign)) if len(foreign) == 1 and not scripts & {'ARABIC', 'LATIN'} else 'mixed'
    if 'ARABIC' in scripts:
        # A Latin acronym/product name does not by itself make an Arabic sentence mixed.
        ar_words = _WORD.findall(arabic_match_text(text).lower())
        raw_words = set(_WORD.findall(_ARABIC_MARKS.sub('', text)))
        for code in ('fa', 'ur'):
            if len(raw_words & _MARKERS[code]) >= 2:
                return code
        latin = {word for word in ar_words if word.isascii()}
        if any(len(latin & _MARKERS[code]) >= 2 for code in ('en', 'fr', 'es', 'de', 'pt')):
            return 'mixed'
        signal = sum(word in _ARABIC or word.startswith('ال') for word in ar_words)
        if signal >= 2 or (signal and len(ar_words) >= 2 and set(ar_words) & _ARABIC):
            return 'ar'
        return 'und-Arab'

    words = set(_WORD.findall(text.lower()))
    counts = {code: len(words & _MARKERS[code]) for code in ('en', 'fr', 'es', 'de', 'pt')}
    # Common short words (e.g. 'que') are not enough to override a language.
    foreign_code = max(('es', 'de', 'pt'), key=counts.__getitem__)
    if counts[foreign_code] >= 2 and counts[foreign_code] > max(counts['en'], counts['fr']):
        return foreign_code
    if min(counts['en'], counts['fr']) >= 2:
        return 'mixed'
    code, _ = detect_language(text)
    if code:
        return code
    winner = max(('en', 'fr'), key=counts.__getitem__)
    if counts[winner] >= 1 and counts[winner] > counts['fr' if winner == 'en' else 'en'] and len(words) >= 2:
        return winner
    return None
