"""Step 3 regressions, mapped to docs.backend.claims_req."""

from dataclasses import FrozenInstanceError

import pytest

from app.services.claim_extractor import extract_claims
from app.services.text_preprocessor import preprocess_text
from tests.claim_examples import EXAMPLES


def extract(raw):
    return extract_claims(preprocess_text(raw))


@pytest.mark.parametrize('case,raw,expected,skips', EXAMPLES, ids=[row[0] for row in EXAMPLES])
def test_reviewed_examples(case, raw, expected, skips):
    pre = preprocess_text(raw)
    result = extract_claims(pre)
    assert tuple((claim.language, claim.text) for claim in result.claims) == expected, case
    assert tuple(item.reason for item in result.skipped) == skips
    for item in (*result.claims, *result.skipped):
        assert pre.normalized_text[item.char_start:item.char_end] == item.text
        assert item.text in item.source_sentence
    assert result.stats.extracted == len(expected)
    assert result.stats.skipped == len(skips)


def test_exact_duplicate_only_and_near_duplicate_flags():
    unique = (
        'The station recorded 300 visitors in 2025.',
        'The station recorded 301 visitors in 2025.',
        'The station recorded 300 visitors in 2026.',
        'The museum recorded 300 visitors in 2025.',
    )
    result = extract(' '.join((*unique, unique[0].replace('station ', 'station   '))))
    assert tuple(claim.text for claim in result.claims) == unique
    assert all('possible_duplicate' in claim.flags for claim in result.claims)
    assert [item.reason for item in result.skipped] == ['exact_duplicate']
    assert (result.stats.candidates, result.stats.duplicates) == (5, 1)


def test_arabic_variants_remain_distinct():
    result = extract('بلغت المبيعات ١٢٪. بلغت المبيعات ١٣٪. بلغت المبيعات ١٢٪.')
    assert [c.text for c in result.claims] == ['بلغت المبيعات ١٢٪.', 'بلغت المبيعات ١٣٪.']
    assert result.stats.duplicates == 1


def test_ambiguous_pronoun_keeps_source_and_context():
    raw = 'The lab developed a battery. It can last ten years. The lab developed a motor. It can last ten years.'
    result = extract(raw)
    claims = [claim for claim in result.claims if claim.reference]
    assert [claim.text for claim in claims] == ['It can last ten years.'] * 2
    assert all(claim.reference == 'It' and 'needs_review' in claim.flags for claim in claims)
    assert all(claim.resolved_text is None and claim.resolved_subject is None for claim in claims)
    assert len({claim.claim_id for claim in result.claims}) == 4
    assert result == extract(raw)
    with pytest.raises(FrozenInstanceError):
        claims[0].text = 'rewritten'


def test_arabic_pronoun_diacritics_and_rtl_span():
    pre = preprocess_text('  😊\n\n  \u200fهِيَ تَدُومُ ١٠ سنوات.  ')
    result = extract_claims(pre)
    claim, = result.claims
    assert claim.text == '\u200fهِيَ تَدُومُ ١٠ سنوات.'
    assert claim.source_sentence == claim.text
    assert pre.normalized_text[claim.char_start:claim.char_end] == claim.text
    assert claim.reference == 'هِيَ'
    assert 'needs_review' in claim.flags


def test_keeps_shared_subject_relative_and_conditional_scope():
    raw = ('The battery can charge a phone and last for ten years. '
           'The battery, which the lab developed, costs $10 and the charge time is short. '
           'If the train opened in 2025, the station was ready.')
    result = extract(raw)
    assert len(result.claims) == 2
    assert all(c.text == c.source_sentence for c in result.claims)
    assert result.skipped[0].reason == 'instruction_or_nonassertion'


def test_document_hint_does_not_override_unsupported_segment():
    result = extract('The lab developed a battery in 2025 and it can store power. Das Wasser ist kalt.')
    assert result.document_language == 'en'
    assert result.detected_languages == ('de', 'en')
    assert result.skipped[0].reason == 'unsupported_language'


def test_unseparable_mixed_sentence_is_not_routed_as_english():
    result = extract('The battery is in the laboratoire حيث تعمل البطارية في المختبر.')
    assert not result.claims
    assert result.skipped[0].reason == 'mixed_language'


def test_blank_input_has_empty_result():
    result = extract(' \n\t ')
    assert result.claims == result.skipped == result.detected_languages == ()
    assert result.stats.sentences == result.stats.candidates == 0


def test_navigation_claim_preserves_text_and_offsets():
    raw = '  Ancient sailors used the stars to navigate the oceans.  '
    pre = preprocess_text(raw)
    result = extract_claims(pre)
    claim, = result.claims
    assert claim.text == 'Ancient sailors used the stars to navigate the oceans.'
    assert claim.language == 'en'
    assert pre.normalized_text[claim.char_start:claim.char_end] == claim.text
