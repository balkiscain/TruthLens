"""Tests for the visual-routing category classifier (frontend milestone, Phase 2).

Categories are routing hints only. These tests check routing behaviour, confidence
rules, grouping and the API contract. They do not measure accuracy: no manually
reviewed evaluation set exists yet, so no accuracy figure is claimed.
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.api.routes import get_pipeline
from app.config import settings
from app.main import app
from app.schemas.analysis_schema import AnalysisResponse
from app.services.analysis_pipeline import build_default_pipeline
from app.services.category_classifier import (
    CATEGORIES,
    OTHER,
    classify_claim,
    group_by_primary,
)


# --- single-category routing in each supported language -------------------------

@pytest.mark.parametrize(
    ('text', 'expected'),
    [
        ('Ancient Romans built long roads across the empire.', 'history'),  # EN
        ('Le poisson vit dans l\'océan profond.', 'marine_biology'),         # FR, accents folded
        ('يعيش الحوت في البحر', 'marine_biology'),                            # MSA, clitic ال stripped
        ('يلعب الفريق مباراة كرة القدم', 'sports'),                           # MSA
        ('Les chercheurs ont inventé une nouvelle batterie pour téléphone.', 'technology'),  # FR
    ],
)
def test_single_domain_claims_route_to_their_category(text: str, expected: str) -> None:
    result = classify_claim('c1', text)
    assert result.primary == expected
    assert result.confidence > 0
    assert result.primary in CATEGORIES


def test_confidence_is_documented_heuristic_value_for_two_hits() -> None:
    # 2 hits in one category: min(0.9, 0.3 + 0.2*2) * 1.0 = 0.7
    result = classify_claim('c1', 'Ancient Romans built roads across the empire.')
    assert result.confidence == 0.7
    assert result.secondary == ()


# --- ambiguity and absence never invent a category --------------------------------

def test_no_lexicon_match_is_explicit_other_with_zero_confidence() -> None:
    result = classify_claim('c1', 'The meeting was held on Tuesday.')
    assert result.primary == OTHER
    assert result.confidence == 0.0
    assert result.secondary == ()
    assert result.matched_terms == ()


def test_tied_domains_stay_other_but_keep_candidates_for_journey() -> None:
    # sailors/ancient -> history, stars -> astronomy, oceans -> marine: no clear winner.
    result = classify_claim('c1', 'Ancient sailors used stars to navigate the oceans.')
    assert result.primary == OTHER
    assert result.confidence < 0.3
    assert set(result.secondary) == {'history', 'astronomy', 'marine_biology'}


def test_scientist_and_technology_tie_is_other_not_a_guess() -> None:
    result = classify_claim('c1', 'Scientists have discovered a new technology.')
    assert result.primary == OTHER
    assert set(result.secondary) == {'science', 'technology'}


# --- Unicode, Arabic-Indic digits and identifiers ---------------------------------

def test_arabic_indic_digits_do_not_break_matching() -> None:
    text = 'في عام ٢٠٢٥ اكتشف العلماء بطارية جديدة'
    result = classify_claim('ar-1', text)
    # 'علماء' (science) and 'بطارية' (technology) tie at one hit each -> explicit other, both kept as candidates
    assert result.primary == OTHER
    assert set(result.secondary) == {'science', 'technology'}
    assert 'بطارية' in result.matched_terms


def test_claim_id_is_preserved_unchanged() -> None:
    result = classify_claim('claim-xyz-7', 'The ocean is deep.')
    assert result.claim_id == 'claim-xyz-7'


# --- grouping keeps original IDs --------------------------------------------------

def test_group_by_primary_keeps_every_claim_id_once_in_taxonomy_order() -> None:
    items = [
        classify_claim('a', 'The ocean is deep.'),           # marine_biology
        classify_claim('b', 'The meeting was held on Tuesday.'),  # other
        classify_claim('c', 'Ancient Romans built roads across the empire.'),  # history
        classify_claim('d', 'Whales swim in the sea.'),      # marine_biology
    ]
    groups = group_by_primary(items)
    assert [g.category for g in groups] == ['history', 'marine_biology', OTHER]
    flat = [claim_id for g in groups for claim_id in g.claim_ids]
    assert sorted(flat) == ['a', 'b', 'c', 'd']
    assert dict((g.category, g.claim_ids) for g in groups)['marine_biology'] == ('a', 'd')


# --- API contract -----------------------------------------------------------------

@pytest.fixture
def offline_api():
    no_keys = SimpleNamespace(
        tavily_api_key=None, tavily_timeout_seconds=4,
        glm_api_key=None, glm_base_url='open.bigmodel.cn',
        glm_model='glm-5.3-flash', glm_timeout_seconds=8,
    )
    app.dependency_overrides[get_pipeline] = lambda: build_default_pipeline(no_keys)
    yield TestClient(app)
    app.dependency_overrides.pop(get_pipeline, None)


def test_api_returns_category_per_claim_and_groups_referencing_claim_ids(offline_api) -> None:
    text = 'Ancient Romans built roads across the empire. Whales swim in the sea.'
    response = offline_api.post('/api/analyze', json={'text': text})
    assert response.status_code == 200
    body = response.json()
    AnalysisResponse.model_validate(body)

    claim_ids = {item['claim']['claim_id'] for item in body['claims']}
    assert body['claims'] and all(item['category'] for item in body['claims'])
    for item in body['claims']:
        category = item['category']
        assert category['primary'] in CATEGORIES
        assert 'visual' in category['note'].lower()
    grouped_ids = [cid for group in body['category_groups'] for cid in group['claim_ids']]
    assert set(grouped_ids) == claim_ids
    assert len(grouped_ids) == len(claim_ids)


def test_api_category_does_not_change_scores(offline_api, monkeypatch: pytest.MonkeyPatch) -> None:
    """Routing-only guarantee: scores are identical whether or not categories are computed."""
    text = 'Ancient Romans built roads across the empire.'
    with_category = offline_api.post('/api/analyze', json={'text': text}).json()
    import app.api.analysis_view as view
    monkeypatch.setattr(view, 'classify_claims', lambda contexts: ())
    without = offline_api.post('/api/analyze', json={'text': text}).json()
    assert [c['score'] for c in with_category['claims']] == [c['score'] for c in without['claims']]
    assert [c['evidence'] for c in with_category['claims']] == [c['evidence'] for c in without['claims']]
