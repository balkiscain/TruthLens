"""Reviewed fixtures for the narrow Step 6 rules, not an accuracy benchmark."""

from dataclasses import replace
from datetime import date, datetime, timezone

import pytest

from app.services.claim_extractor import Claim, extract_claims
from app.services.entity_context import enrich_claim, enrich_claims
from app.services.evidence_analysis import EvidenceAnalyzer
from app.services.evidence_comparison import compare
from app.services.evidence_retrieval import EvidenceRetriever
from app.services.search_provider import SearchHit, SearchResponse
from app.services.source_acquisition import SourceContent
from app.services.text_preprocessor import preprocess_text


@pytest.mark.parametrize(('lang', 'claim', 'affirmation', 'denial'), [
    ('en', 'The laboratory is in Paris.', 'The laboratory is in Paris.', 'The laboratory is not in Paris.'),
    ('fr', 'Le laboratoire est à Paris.', 'Le laboratoire est à Paris.', 'Le laboratoire n’est pas à Paris.'),
    ('ar', 'تَدُومُ البَطَّارِيَّةُ ١٠ سنوات۔', 'تدوم البطارية 10 سنوات۔', None),
    ('ar', 'البطارية تَدُومُ ١٠ سنوات۔', 'البطارية تدوم 10 سنوات۔', 'البطارية لا تدوم ١٠ سنوات۔'),
])
def test_tc3_literal_assertions_and_denials(lang, claim, affirmation, denial):
    context = context_for(claim, lang)
    text = '📄\n  ' + affirmation + '\n'
    result = compare(context, text)
    assert result.assessment == 'supports' and result.passage_language == lang
    excerpt, = result.excerpts
    assert text[excerpt.char_start:excerpt.char_end] == excerpt.text == affirmation
    if denial:
        assert compare(context, denial).assessment == 'contradicts'
        conflict = compare(context, affirmation + ' ' + denial)
        assert conflict.assessment == 'insufficient' and conflict.reason == 'conflicting_passages'
        assert [part.text for part in conflict.excerpts] == [affirmation, denial]


def context_for(text, lang='en', **kwargs):
    return enrich_claim(Claim('fixture', text, text, 5, 5 + len(text), lang, 'factual', 0.8, **kwargs))


@pytest.mark.parametrize(('text', 'reason'), [
    ('MIT opened a new office in Paris in 2025.', 'no_direct_statement'),
    ('MIT recorded 100 tests in Paris in 2024.', 'different_temporal_detail'),
    ('MIT recorded 90 tests in Paris in 2025.', 'different_quantity_or_unit'),
    ('MIT recorded 100 tests in Paris in 2025. MIT recorded 90 tests in Paris in 2025.', 'conflicting_details'),
    ('According to the allegation, MIT recorded 100 tests in Paris in 2025.', 'no_direct_statement'),
    ('The speaker said: «MIT recorded 100 tests in Paris in 2025.»', 'no_direct_statement'),
    ('Unverified allegation:\n\nMIT recorded 100 tests in Paris in 2025.', 'no_direct_statement'),
    ('MIT recorded 100 tests in Paris in 2025', 'no_direct_statement'),
])
def test_tc3_abstains_when_context_or_details_are_missing(text, reason):
    result = compare(context_for('MIT recorded 100 tests in Paris in 2025.'), text)
    assert result.assessment == 'insufficient' and result.reason == reason
    if reason.startswith('different'):
        assert result.excerpts[0].text == text


def test_tc3_unsupported_languages_and_ambiguous_context():
    english = context_for('The laboratory is in Paris.')
    assert compare(english, 'Le laboratoire est à Paris.').reason == 'unsupported_or_uncertain_language_pair'
    assert compare(context_for('Das Labor ist in Paris.', 'de'), 'Das Labor ist in Paris.').reason == 'unsupported_claim_language'
    assert compare(context_for('It is in Paris.', reference='It'), 'It is in Paris.').reason == 'ambiguous_claim_context'
    scoped = context_for('The samples are at least 5 kg.')
    assert compare(scoped, 'The samples are not at least 5 kg.').assessment == 'insufficient'


class Provider:
    name = 'fixture'

    def __init__(self, hits):
        self.hits = hits

    def search(self, query, *, limit):
        return SearchResponse(self.hits[query.language], 'fixture-request')


class Fetcher:
    def __init__(self, pages):
        self.pages = pages
        self.calls = []

    def fetch(self, url):
        self.calls.append(url)
        value = self.pages[url]
        if isinstance(value, Exception):
            raise value
        return SourceContent(url, url.partition('#')[0] + '/final', 'ok', value, datetime.now(timezone.utc))


def evidence_for(text, hits):
    context = enrich_claims(extract_claims(preprocess_text(text)))
    return EvidenceRetriever(Provider(hits)).retrieve(context)


def test_tc4_mixed_pipeline_preserves_claim_evidence_and_exact_excerpts():
    en = 'The laboratory is in Paris.'
    fr = 'Le laboratoire est à Paris.'
    ar = 'البطارية تدوم ١٠ سنوات۔'
    url = 'https://example.org/report#text'
    failed_url = 'https://example.org/failure'
    source = SearchHit(url, 'Report', published_date='2025-03-11')
    broken = SearchHit(failed_url, 'Failure', snippet=en)
    evidence = evidence_for(f'{en} {fr} {ar} Das Wasser ist kalt.',
                            {'en': (source, broken), 'fr': (source,), 'ar': (source,)})
    page = f'📄\n{en}\nLe laboratoire n’est pas à Paris.\nالبطارية تَدُومُ ١٠ سنوات۔'
    fetcher = Fetcher({url: page, failed_url: RuntimeError('private error payload')})
    analysis = EvidenceAnalyzer(fetcher).analyze(evidence)
    assert analysis.evidence is evidence and analysis.fetches_attempted == 2
    assert len(fetcher.calls) == 2 and set(fetcher.calls) == {url, failed_url}
    assert len(analysis.claims) == 3
    assert evidence.context.extraction.skipped[0].reason == 'unsupported_language'
    for claim, original, assessment in zip(analysis.claims, evidence.claims,
                                           ('supports', 'contradicts', 'supports'), strict=True):
        assert claim.evidence is original
        assessed = next(a for a in claim.assessments if a.original_url == url)
        assert assessed.candidate is next(c for c in original.candidates if c.primary.hit is source)
        assert assessed.evidence_id == assessed.candidate.evidence_id and assessed.claim_id == original.context.claim.claim_id
        assert assessed.assessment == assessment and assessed.content_origin == 'fetched_page'
        assert assessed.claim_language == assessed.passage_language == original.context.claim.language
        assert assessed.final_url == 'https://example.org/report/final'
        assert assessed.publication_date == date(2025, 3, 11)
        assert assessed.analyzed_at >= assessed.source.fetched_at >= assessed.retrieved_at
        assert assessed.observation.request_id == 'fixture-request'
        excerpt, = assessed.excerpts
        assert assessed.content_text[excerpt.char_start:excerpt.char_end] == excerpt.text
        if assessed.claim_language == 'ar':
            assert excerpt.text == 'البطارية تَدُومُ ١٠ سنوات۔'
    failed = next(a for a in analysis.claims[0].assessments if a.original_url == failed_url)
    assert failed.assessment == 'insufficient' and failed.content_origin == 'search_snippet'
    assert failed.source.status == 'fetch_error' and failed.final_url is None
    assert failed.reason == 'snippet_only' and failed.excerpts[0].text == en
    assert 'private error payload' not in repr(analysis)


def test_tc4_disabled_budget_and_page_precedence():
    claim = 'The laboratory is in Paris.'
    first = 'https://example.org/a'
    second = 'https://example.org/b'
    evidence = evidence_for(claim, {'en': (SearchHit(first, snippet=claim), SearchHit(second, snippet=claim))})
    disabled = EvidenceAnalyzer().analyze(evidence)
    assert disabled.fetches_attempted == 0
    assert all(a.source.status == 'fetch_disabled' and a.assessment == 'insufficient'
               for a in disabled.claims[0].assessments)
    fetcher = Fetcher({first: 'The laboratory recorded new results.'})
    result = EvidenceAnalyzer(fetcher, max_fetches=1).analyze(evidence)
    page, snippet = result.claims[0].assessments
    assert page.content_origin == 'fetched_page' and page.assessment == 'insufficient' and not page.excerpts
    assert snippet.source.status == 'fetch_budget_exhausted' and snippet.reason == 'snippet_only'


def test_tc4_mismatched_candidate_never_fetches():
    evidence = evidence_for('The laboratory is in Paris.', {'en': (SearchHit('https://example.org/article'),)})
    original, = evidence.claims
    candidate, = original.candidates
    altered = replace(evidence, claims=(replace(original, candidates=(replace(candidate, claim_id='other'),)),))
    fetcher = Fetcher({})
    assessment, = EvidenceAnalyzer(fetcher).analyze(altered).claims[0].assessments
    assert assessment.reason == 'candidate_claim_mismatch' and not fetcher.calls
