"""Hand-labeled regression fixtures, not a general accuracy benchmark."""

from dataclasses import FrozenInstanceError

import pytest

from app.services.claim_extractor import Claim, extract_claims
from app.services.entity_context import enrich_claim, enrich_claims
from app.services.text_preprocessor import preprocess_text


def claim_for(text, language, offset=0, **kwargs):
    return Claim('fixture', text, text, offset, offset + len(text), language, 'factual', 0.8, **kwargs)


def mentions(context):
    return [(a.kind, a.span.text, a.value, a.unit) for a in context.annotations]


def roles(relation):
    return tuple(s.text if s else None for s in (relation.subject, relation.action, relation.object))


def check_spans(context, normalized):
    spans = [a.span for a in context.annotations] + list(context.qualifiers)
    for relation in context.relations:
        spans.extend(s for s in (relation.subject, relation.action, relation.object) if s)
        spans.extend(relation.qualifiers)
    for span in spans:
        assert context.claim.char_start <= span.char_start < span.char_end <= context.claim.char_end
        assert normalized[span.char_start:span.char_end] == span.text


@pytest.mark.parametrize('language,text,expected,expected_roles', [
    ('en', 'Dr. Alice Martin at MIT developed a battery in Paris on March 5, 2025.', [
        ('person', 'Alice Martin', None, None), ('organization', 'MIT', None, None),
        ('location', 'Paris', None, None), ('date', 'March 5, 2025', '2025-03-05', None),
    ], ('Dr. Alice Martin at MIT', 'developed', 'a battery')),
    ('fr', 'Marie Curie a publié un rapport à Paris le 5 mars 1925.', [
        ('person', 'Marie Curie', None, None), ('location', 'Paris', None, None),
        ('date', '5 mars 1925', '1925-03-05', None),
    ], ('Marie Curie', 'a publié', 'un rapport')),
    ('ar', '\u200fطَوَّرَتْ جَامِعَةُ القَاهِرَةِ بَطَّارِيَّةً في القاهرة يوم ٥ مَارِسَ ٢٠٢٥۔', [
        ('organization', 'جَامِعَةُ القَاهِرَةِ', None, None), ('location', 'القاهرة', None, None),
        ('date', '٥ مَارِسَ ٢٠٢٥', '2025-03-05', None),
    ], ('جَامِعَةُ القَاهِرَةِ', 'طَوَّرَتْ', 'بَطَّارِيَّةً')),
], ids=['english', 'french', 'msa'])
def test_tc1_named_entities_dates_and_roles(language, text, expected, expected_roles):
    prefix = '😀\n\n'
    context = enrich_claim(claim_for(text, language, len(prefix)))
    assert mentions(context) == expected
    assert [roles(r) for r in context.relations] == [expected_roles]
    check_spans(context, prefix + text)


@pytest.mark.parametrize('language,text,expected', [
    ('en', 'MIT recorded at least 300 tests, 12.5%, USD 1,200.50 and five seconds yesterday.', [
        ('organization', 'MIT', None, None), ('number', '300', '300', None),
        ('percentage', '12.5%', '12.5', '%'), ('money', 'USD 1,200.50', '1200.50', 'USD'),
        ('duration', 'five seconds', '5', 's'), ('relative_time', 'yesterday', None, None)]),
    ('fr', 'Le CNRS a mesuré 3,5 kg, 1 234,50 € et 12,5 % la semaine dernière.', [
        ('organization', 'CNRS', None, None), ('measurement', '3,5 kg', '3.5', 'kg'),
        ('money', '1 234,50 €', '1234.50', 'EUR'), ('percentage', '12,5 %', '12.5', '%'),
        ('relative_time', 'la semaine dernière', None, None)]),
    ('ar', 'سَجَّلَ أَحْمَدُ زُوَيْل ١٢٫٥٪، وبلغ السعر ١٬٢٥٠ EGP والوزن ٣ كِيلُوغْرَام أَمْسِ۔', [
        ('person', 'أَحْمَدُ زُوَيْل', None, None), ('percentage', '١٢٫٥٪', '12.5', '%'),
        ('money', '١٬٢٥٠ EGP', '1250', 'EGP'), ('measurement', '٣ كِيلُوغْرَام', '3', 'kg'),
        ('relative_time', 'أَمْسِ', None, None)]),
], ids=['english', 'french', 'msa'])
def test_tc1_quantities_and_relative_time(language, text, expected):
    context = enrich_claim(claim_for(text, language))
    assert mentions(context) == expected
    assert context.annotations[-1].flags == ('unresolved_time_anchor',)
    check_spans(context, text)


def test_tc1_multiple_regions_and_local_qualifiers():
    text = 'MIT recorded at least 300 tests in 2025; NASA published a report in Canada from 2020–2024.'
    context = enrich_claim(claim_for(text, 'en'))
    assert [roles(r) for r in context.relations] == [
        ('MIT', 'recorded', 'at least 300 tests'), ('NASA', 'published', 'a report')]
    assert [[q.text for q in r.qualifiers] for r in context.relations] == [['at least'], []]
    assert mentions(context) == [
        ('organization', 'MIT', None, None), ('number', '300', '300', None),
        ('year', '2025', '2025', None), ('organization', 'NASA', None, None),
        ('country', 'Canada', None, None), ('time_period', '2020–2024', '2020/2024', None)]
    check_spans(context, text)


def test_tc2_ambiguities_stay_unresolved():
    text = 'Jordan recorded $12 on 02/03/2025 and published the result on 2025-02-30.'
    context = enrich_claim(claim_for(text, 'en'))
    assert mentions(context) == [('named_entity', 'Jordan', None, None), ('money', '$12', '12', None),
                                 ('date', '02/03/2025', None, None), ('date', '2025-02-30', None, None)]
    assert [a.flags for a in context.annotations] == [('ambiguous_entity_type',), ('ambiguous_currency',),
                                                      ('ambiguous_date_order',), ('invalid_date',)]
    assert not context.relations
    context = enrich_claim(claim_for('It published a report last year.', 'en', reference='It'))
    relation, = context.relations
    assert roles(relation) == (None, 'published', 'a report')
    assert context.flags == ('unresolved_reference',)


def test_tc2_missing_context_and_passive_voice():
    context = enrich_claim(claim_for('The Earth is round.', 'en'))
    assert context.annotations == context.relations == ()
    passive = enrich_claim(claim_for('A report was published by NASA.', 'en'))
    assert mentions(passive) == [('organization', 'NASA', None, None)]
    assert not passive.relations


def test_tc2_dates_are_not_objects_and_unclear_numbers_are_not_normalized():
    french = 'Le CNRS a publié le 5 mars 2025.'
    context = enrich_claim(claim_for(french, 'fr'))
    assert [roles(r) for r in context.relations] == [('Le CNRS', 'a publié', None)]
    assert mentions(context)[-1] == ('date', '5 mars 2025', '2025-03-05', None)
    arabic = 'سجلت جامعة القاهرة ٣٠٠٠ اختبار خلال ٢٠٢٠–٢٠٢٤۔'
    context = enrich_claim(claim_for(arabic, 'ar'))
    assert mentions(context)[-1] == ('time_period', '٢٠٢٠–٢٠٢٤', '2020/2024', None)
    check_spans(context, arabic)
    context = enrich_claim(claim_for('Le CNRS a enregistré 1.234 kg.', 'fr'))
    assert mentions(context)[-1] == ('measurement', '1.234 kg', None, 'kg')
    assert context.annotations[-1].flags == ('ambiguous_number',)


def test_tc3_pipeline_preserves_claims_and_skips():
    pre = preprocess_text('  😊\n\nThe lab at MIT developed a battery in 2025; '
                          'بلغت المبيعات ١٢٫٥٪ في ٢٠٢٦. Les ventes du CNRS ont augmenté. '
                          'Das Wasser ist kalt. The battery is in the lab حيث تعمل البطارية في المختبر.')
    extraction = extract_claims(pre)
    context = enrich_claims(extraction)
    assert context.extraction is extraction
    assert [item.reason for item in context.extraction.skipped] == ['unknown_language', 'unsupported_language', 'mixed_language']
    assert [item.claim.language for item in context.claims] == ['en', 'ar', 'fr']
    for original, enriched in zip(extraction.claims, context.claims, strict=True):
        assert enriched.claim is original
        check_spans(enriched, pre.normalized_text)
    assert [[a.span.text for a in item.annotations] for item in context.claims] == [
        ['MIT', '2025'], ['١٢٫٥٪', '٢٠٢٦'], ['CNRS']]
    with pytest.raises(FrozenInstanceError):
        context.claims[0].annotations[0].span.text = 'changed'


def test_tc3_direct_mixed_and_unsupported_claims():
    text = 'MIT recorded a mass of 3.5 kg; بلغت المبيعات ١٢٫٥٪ في ٢٠٢٥؛ Das Wasser ist kalt.'
    context = enrich_claim(claim_for(text, 'mixed'))
    assert [a.span.text for a in context.annotations] == ['MIT', '3.5 kg', '١٢٫٥٪', '٢٠٢٥']
    assert context.flags == ('unsupported_language',)
    check_spans(context, text)
    text = 'MIT reported أن النسبة بلغت ١٢٫٥٪ يوم أمس.'
    context = enrich_claim(claim_for(text, 'mixed'))
    assert [a.span.text for a in context.annotations] == ['MIT', '١٢٫٥٪']
    assert context.flags == ('mixed_language_partial',)
    assert not context.relations
    context = enrich_claim(claim_for('NASA meldet 10 % in Berlin.', 'de'))
    assert context.flags == ('unsupported_language',)
    assert context.annotations == context.relations == ()
