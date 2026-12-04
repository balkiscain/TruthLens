"""Subject-category classification for visual routing (Phase 2 of the frontend milestone).

Deterministic, offline and rule-based: a small EN/FR/MSA lexicon per taxonomy category.
Categories choose a frontend environment only. They never feed retrieval, evidence
assessment, scoring or any truth judgement, and a category never implies truth.

Confidence is a heuristic over lexicon matches, not a probability:
- primary hits 0 -> `other` with confidence 0.0 (no invented category);
- confidence = min(0.9, 0.3 + 0.2 * primary_hits) * primary_share;
- confidence below MIN_CONFIDENCE -> `other` (ambiguous claims stay explicit).
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from typing import Iterable

from app.services.entity_context import ClaimContext

__all__ = [
    'CATEGORIES', 'OTHER', 'CLASSIFIER_METHOD', 'ClaimCategory', 'CategoryGroup',
    'classify_claim', 'classify_claims', 'group_by_primary',
]

OTHER = 'other'
CLASSIFIER_METHOD = 'keyword_lexicon_v1'
MIN_CONFIDENCE = 0.3
MAX_SECONDARY = 2
MAX_CANDIDATES = 3  # for ambiguous claims, how many lexicon candidates to keep (journey stops)
SECONDARY_SHARE = 0.4  # a secondary category needs at least 40% of the primary's hits

# Taxonomy order is also the deterministic tie-breaker.
_LEXICON: dict[str, tuple[str, ...]] = {
    'literature': (
        'novel', 'poem', 'poet', 'author', 'book', 'literature', 'library', 'writer', 'novelist',
        'roman', 'poème', 'poète', 'auteur', 'livre', 'littérature', 'bibliothèque', 'écrivain',
        'رواية', 'شاعر', 'كتاب', 'أدب', 'مكتبة', 'كاتب',
    ),
    'history': (
        'history', 'historical', 'century', 'ancient', 'empire', 'king', 'dynasty', 'medieval',
        'revolution', 'war', 'histoire', 'siècle', 'ancien', 'empire', 'roi', 'guerre', 'médiéval',
        'تاريخ', 'قرن', 'حرب', 'امبراطورية', 'ملك', 'قديم', 'عصر',
    ),
    'marine_biology': (
        'ocean', 'oceans', 'sea', 'seas', 'marine', 'whale', 'whales', 'fish', 'coral', 'dolphin', 'shark', 'reef',
        'océan', 'mer', 'marin', 'baleine', 'poisson', 'corail', 'requin',
        'محيط', 'بحر', 'حوت', 'سمك', 'مرجان', 'بحري',
    ),
    'biology': (
        'cell', 'cells', 'gene', 'dna', 'species', 'bacteria', 'plant', 'plants', 'animal', 'animals',
        'evolution', 'organism', 'biology', 'cellule', 'espèce', 'bactérie', 'plante', 'animal',
        'خلية', 'جين', 'نوع', 'بكتيريا', 'نبات', 'حيوان', 'كائن', 'أحياء',
    ),
    'aerospace': (
        'rocket', 'aircraft', 'airplane', 'satellite', 'flight', 'aerospace', 'jet', 'spacecraft',
        'fusée', 'avion', 'vol', 'aérospatial', 'aéronef',
        'صاروخ', 'طائرة', 'طيران', 'فضائي', 'مركبة',
    ),
    'astronomy': (
        'star', 'stars', 'planet', 'planets', 'galaxy', 'telescope', 'moon', 'sun', 'astronomy',
        'comet', 'nebula', 'étoile', 'étoiles', 'planète', 'galaxie', 'télescope', 'lune', 'soleil',
        'astronomie', 'نجم', 'نجوم', 'كوكب', 'مجرة', 'تلسكوب', 'قمر', 'شمس', 'فلك', 'كواكب',
    ),
    'gastronomy': (
        'food', 'recipe', 'cuisine', 'cook', 'dish', 'wine', 'cheese', 'bread', 'restaurant', 'chef',
        'nourriture', 'recette', 'cuisine', 'cuisiner', 'plat', 'vin', 'fromage', 'pain', 'aliment',
        'طعام', 'وصفة', 'مطبخ', 'طبخ', 'طبق', 'نبيذ', 'جبن', 'خبز', 'مطعم', 'طاهي',
    ),
    'science': (
        'scientist', 'scientists', 'experiment', 'theory', 'physics', 'chemistry', 'chemical', 'laboratory',
        'scientifique', 'scientifiques', 'expérience', 'théorie', 'physique', 'chimie', 'laboratoire',
        'علماء', 'عالم', 'تجربة', 'نظرية', 'فيزياء', 'كيمياء', 'مختبر',
    ),
    'technology': (
        'battery', 'batteries', 'technology', 'software', 'computer', 'internet', 'phone', 'chip', 'robot',
        'device', 'devices', 'artificial intelligence',
        'batterie', 'technologie', 'logiciel', 'ordinateur', 'téléphone', 'puce', 'appareil',
        'intelligence artificielle',
        'تقنية', 'تكنولوجيا', 'برنامج', 'حاسوب', 'بطارية', 'هاتف', 'روبوت', 'جهاز', 'ذكاء اصطناعي',
    ),
    'medicine': (
        'disease', 'patient', 'patients', 'drug', 'drugs', 'vaccine', 'hospital', 'doctor', 'cancer',
        'treatment', 'virus', 'medicine', 'medical',
        'maladie', 'médicament', 'vaccin', 'hôpital', 'médecin', 'traitement', 'virus', 'médical',
        'مرض', 'مريض', 'دواء', 'لقاح', 'مستشفى', 'طبيب', 'علاج', 'فيروس', 'طبي',
    ),
    'geography': (
        'country', 'countries', 'city', 'cities', 'river', 'mountain', 'mountains', 'continent', 'capital',
        'region', 'pays', 'ville', 'villes', 'fleuve', 'montagne', 'continent', 'capitale', 'région',
        'بلد', 'بلدان', 'مدينة', 'نهر', 'جبل', 'قارة', 'عاصمة', 'منطقة',
    ),
    'economics': (
        'economy', 'economic', 'gdp', 'inflation', 'price', 'prices', 'market', 'trade', 'bank', 'currency',
        'tax', 'unemployment', 'économie', 'économique', 'prix', 'marché', 'commerce', 'banque', 'monnaie',
        'impôt', 'chômage', 'اقتصاد', 'اقتصادي', 'سعر', 'أسعار', 'سوق', 'تجارة', 'بنك', 'عملة',
        'ضريبة', 'بطالة', 'تضخم',
    ),
    'sports': (
        'football', 'soccer', 'match', 'team', 'player', 'players', 'olympic', 'olympics', 'tournament',
        'goal', 'league', 'sport', 'sports', 'championship',
        'équipe', 'joueur', 'joueurs', 'tournoi', 'ligue', 'sport', 'sports', 'championnat',
        'رياضة', 'فريق', 'لاعب', 'مباراة', 'بطولة', 'هدف', 'دوري', 'أولمبي', 'رياضي',
    ),
    'art': (
        'painting', 'painter', 'sculpture', 'museum', 'music', 'film', 'movie', 'artist', 'gallery', 'art',
        'concert', 'peinture', 'peintre', 'sculpture', 'musée', 'musique', 'artiste', 'galerie', 'art',
        'لوحة', 'رسام', 'متحف', 'موسيقى', 'فيلم', 'فنان', 'فن', 'معرض',
    ),
}

CATEGORIES: tuple[str, ...] = (*_LEXICON, OTHER)

_TOKEN_RE = re.compile(r'[^\W\d_]+')
_ARABIC_ALEF = str.maketrans({'أ': 'ا', 'إ': 'ا', 'آ': 'ا', 'ٱ': 'ا'})


def _normalize(text: str) -> str:
    """Lowercase, drop diacritics and tatweel, fold Arabic alef forms. Same for lexicon and claims."""
    decomposed = unicodedata.normalize('NFD', text.lower())
    stripped = ''.join(ch for ch in decomposed if unicodedata.category(ch) != 'Mn' and ch != 'ـ')
    return unicodedata.normalize('NFC', stripped).translate(_ARABIC_ALEF)


def _token_forms(token: str) -> set[str]:
    """Token plus Arabic clitic-stripped forms (ال, و) so 'الرياضة' matches 'رياضة'."""
    forms = {token}
    if token.startswith('ال') and len(token) > 3:
        forms.add(token[2:])
    if token.startswith('و') and len(token) > 3:
        forms.add(token[1:])
    return forms


_NORMALIZED_LEXICON = {cat: tuple(_normalize(term) for term in terms) for cat, terms in _LEXICON.items()}


@dataclass(frozen=True)
class ClaimCategory:
    """Visual-routing category for one claim. Never a truth signal."""

    claim_id: str
    primary: str
    secondary: tuple[str, ...]
    confidence: float  # heuristic lexicon confidence, not a probability
    matched_terms: tuple[str, ...]
    method: str = CLASSIFIER_METHOD


@dataclass(frozen=True)
class CategoryGroup:
    """Claims that share a primary category. Original claim IDs are kept."""

    category: str
    claim_ids: tuple[str, ...]


def classify_claim(claim_id: str, text: str) -> ClaimCategory:
    normalized = _normalize(text)
    tokens: set[str] = set()
    for match in _TOKEN_RE.finditer(normalized):
        tokens |= _token_forms(match.group(0))
    padded = f' {normalized} '

    hits: dict[str, list[str]] = {}
    for category, terms in _NORMALIZED_LEXICON.items():
        found = []
        for term in terms:
            if ' ' in term:
                if f' {term} ' in padded:
                    found.append(term)
            elif term in tokens:
                found.append(term)
        if found:
            hits[category] = list(dict.fromkeys(found))

    if not hits:
        return ClaimCategory(claim_id, OTHER, (), 0.0, ())

    total = sum(len(terms) for terms in hits.values())
    order = {cat: index for index, cat in enumerate(_LEXICON)}
    ranked = sorted(hits, key=lambda c: (-len(hits[c]), order[c]))
    primary = ranked[0]
    primary_hits = len(hits[primary])
    share = primary_hits / total
    confidence = round(min(0.9, 0.3 + 0.2 * primary_hits) * share, 2)
    matched = tuple(dict.fromkeys(term for cat in ranked for term in hits[cat]))

    if confidence < MIN_CONFIDENCE:
        # Ambiguous: primary stays explicit `other`. Lexicon candidates are kept as
        # secondary so a multi-subject claim can still be routed through several stops.
        return ClaimCategory(claim_id, OTHER, tuple(ranked[:MAX_CANDIDATES]), confidence, matched)

    secondary = tuple(
        cat for cat in ranked[1:]
        if len(hits[cat]) >= SECONDARY_SHARE * primary_hits
    )[:MAX_SECONDARY]
    return ClaimCategory(claim_id, primary, secondary, confidence, matched)


def classify_claims(contexts: Iterable[ClaimContext]) -> tuple[ClaimCategory, ...]:
    return tuple(classify_claim(context.claim.claim_id, context.claim.text) for context in contexts)


def group_by_primary(categories: Iterable[ClaimCategory]) -> tuple[CategoryGroup, ...]:
    """One group per primary category, in taxonomy order. Claim IDs are preserved."""
    buckets: dict[str, list[str]] = {}
    for item in categories:
        buckets.setdefault(item.primary, []).append(item.claim_id)
    return tuple(CategoryGroup(cat, tuple(buckets[cat])) for cat in CATEGORIES if cat in buckets)
