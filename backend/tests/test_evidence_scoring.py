"""Deterministic scoring fixtures; not a claim-truth accuracy benchmark."""

from dataclasses import replace
from datetime import datetime, timezone

from app.services.claim_extractor import extract_claims
from app.services.entity_context import enrich_claims
from app.services.evidence_analysis import EvidenceAnalyzer
from app.services.evidence_retrieval import EvidenceRetriever, Relevance
from app.services.evidence_scoring import score_analysis
from app.services.search_provider import SearchHit, SearchResponse
from app.services.source_acquisition import SourceContent
from app.services.text_preprocessor import preprocess_text

CLAIM = 'The laboratory is in Paris.'


class Provider:
    name = 'fixture'

    def __init__(self, hits):
        self.hits = hits

    def search(self, query, *, limit):
        return SearchResponse(tuple(self.hits[:limit]), 'fixture-id')


class Fetcher:
    def __init__(self, pages):
        self.pages = pages

    def fetch(self, url):
        return SourceContent(url, url, 'ok', self.pages[url], datetime.now(timezone.utc))


def make_result(specs=(), *, text=CLAIM, status=None):
    context = enrich_claims(extract_claims(preprocess_text(text)))
    hits = tuple(SearchHit(
        url=spec['url'], title=spec.get('title', 'Paris laboratory'),
        snippet=spec.get('snippet', text), language=spec.get('source_language', 'en'),
        provider_score=spec.get('provider_score'), provider_rank=spec.get('provider_rank'),
        published_date=spec.get('published_date')) for spec in specs)
    evidence = EvidenceRetriever(Provider(hits)).retrieve(context)
    if status:
        evidence = replace(evidence, claims=tuple(replace(item, status=status) for item in evidence.claims))
    pages = {spec['url']: spec.get('body', CLAIM) for spec in specs if spec.get('fetched', True)}
    return EvidenceAnalyzer(Fetcher(pages) if pages else None).analyze(evidence)


def set_relevance(analysis, relevance):
    updated_claims = []
    for claim in analysis.claims:
        assessments = []
        for assessment in claim.assessments:
            candidate = assessment.candidate
            observations = tuple(replace(obs, relevance=relevance) for obs in candidate.observations)
            primary = replace(candidate.primary, relevance=relevance)
            candidate = replace(candidate, primary=primary, observations=observations)
            assessments.append(replace(assessment, candidate=candidate))
        updated_claims.append(replace(claim, assessments=tuple(assessments)))
    return replace(analysis, claims=tuple(updated_claims))


def only(result):
    assert len(result.claims) == 1
    return result.claims[0]


def test_tc1_no_results_and_failed_retrieval_abstain_preserving_claim():
    empty = only(score_analysis(make_result()))
    assert empty.category == 'insufficient_evidence' and empty.strength_score == 0
    assert empty.claim is empty.claim_assessment.evidence.context.claim
    assert empty.coverage.candidates_retrieved == 0
    failed = only(score_analysis(make_result(status='unavailable')))
    assert failed.category == 'insufficient_evidence'
    assert 'retrieval_unavailable' in failed.uncertainty


def test_tc2_single_support_and_contradiction_tend_not_strongly():
    support = only(score_analysis(make_result([{'url': 'https://one.example/a'}])))
    deny = only(score_analysis(make_result([{'url': 'https://one.example/a',
                                             'body': 'The laboratory is not in Paris.'}])))
    assert support.category == 'tends_to_support' and support.strength_score == 49
    assert deny.category == 'tends_to_contradict' and deny.strength_score == -49
    assert len(support.support_evidence_ids) == len(deny.contradict_evidence_ids) == 1


def test_tc2_two_independent_pages_can_reach_strong_category_and_score_boundary():
    result = only(score_analysis(make_result([
        {'url': 'https://one.example/a'}, {'url': 'https://two.example/a'}])))
    assert result.category == 'strongly_supports' and result.strength_score == 98
    assert result.coverage.independent_domains == 2
    opposite = only(score_analysis(make_result([
        {'url': 'https://one.example/a', 'body': 'The laboratory is not in Paris.'},
        {'url': 'https://two.example/a', 'body': 'The laboratory is not in Paris.'}])))
    assert opposite.category == 'strongly_contradicts' and opposite.strength_score == -98


def test_tc2_exact_thresholds_and_signed_score_boundaries():
    # Relevance .48 => item weight .74; .50 => .75. Two .75 items meet strong weight 1.50.
    below_tendency = Relevance(('a',), 1, ('b', 'c', 'd', 'e'), 15, (), 0, None)
    at_tendency = Relevance(('a',), 1, ('b',), 3, (), 0, None)
    below = only(score_analysis(set_relevance(make_result([{'url': 'https://one.example/a'}]),
                                               below_tendency)))
    assert below.category == 'insufficient_evidence'
    assert below.supporting_weight < 0.75

    tendency = only(score_analysis(set_relevance(make_result([{'url': 'https://one.example/a'}]),
                                                  at_tendency)))
    assert tendency.category == 'tends_to_support' and tendency.supporting_weight == 0.75

    strong_result = make_result([{'url': 'https://one.example/a'}, {'url': 'https://two.example/a'}])
    below_strong = only(score_analysis(set_relevance(strong_result, below_tendency)))
    assert below_strong.category == 'tends_to_support' and below_strong.strength_score == 74
    strong = only(score_analysis(set_relevance(strong_result, at_tendency)))
    assert strong.category == 'strongly_supports' and strong.strength_score == 75

    # Complete relevance is 1.0; independent sources reach the signed scale endpoints.
    maximum = Relevance(('a',), 1, ('b',), 1, ('c',), 1, True)
    full = only(score_analysis(set_relevance(strong_result, maximum)))
    assert full.category == 'strongly_supports' and full.strength_score == 100
    negative = make_result([
        {'url': 'https://one.example/a', 'body': 'The laboratory is not in Paris.'},
        {'url': 'https://two.example/a', 'body': 'The laboratory is not in Paris.'}])
    full_negative = only(score_analysis(set_relevance(negative, maximum)))
    assert full_negative.category == 'strongly_contradicts' and full_negative.strength_score == -100


def test_tc3_balanced_opposition_is_mixed_and_insufficient_items_are_explained():
    mixed = only(score_analysis(make_result([
        {'url': 'https://one.example/a'},
        {'url': 'https://two.example/a', 'body': 'The laboratory is not in Paris.'}])))
    assert mixed.category == 'mixed_or_conflicting' and mixed.strength_score == 0
    assert len(mixed.support_evidence_ids) == len(mixed.contradict_evidence_ids) == 1
    weak = only(score_analysis(make_result([
        {'url': 'https://one.example/a', 'body': 'A report is available.'}])))
    assert weak.category == 'insufficient_evidence'
    assert len(weak.insufficient_evidence_ids) == 1


def test_tc4_duplicate_urls_observations_and_publisher_pages_do_not_inflate():
    duplicate = only(score_analysis(make_result([
        {'url': 'https://same.example/a#one'}, {'url': 'https://same.example/a#two'}])))
    assert duplicate.coverage.independent_domains == 1
    assert len(duplicate.support_evidence_ids) == 1
    same_publisher = only(score_analysis(make_result([
        {'url': 'https://same.example/a'}, {'url': 'https://same.example/b'}])))
    assert same_publisher.category == 'tends_to_support'
    assert same_publisher.strength_score == 49 and same_publisher.coverage.independent_domains == 1
    assert any('same_publisher_not_independent' == c.reason for c in same_publisher.contributions)


def test_tc4_same_publisher_conflict_is_disclosed_and_not_counted_twice():
    conflict = only(score_analysis(make_result([
        {'url': 'https://same.example/a'},
        {'url': 'https://same.example/b', 'body': 'The laboratory is not in Paris.'}])))
    assert conflict.category == 'insufficient_evidence' and conflict.strength_score == 0
    assert conflict.supporting_weight == conflict.contradicting_weight == 0
    assert 'same_publisher_has_conflicting_assessments' in conflict.uncertainty


def test_tc5_snippet_only_and_fetched_pages_are_distinguished():
    # Step 6 deliberately labels snippet-only candidates insufficient; scorer must not upgrade them.
    context = enrich_claims(extract_claims(preprocess_text(CLAIM)))
    hits = (SearchHit('https://snippet.example/a', title='Paris laboratory', snippet=CLAIM),)
    evidence = EvidenceRetriever(Provider(hits)).retrieve(context)
    snippet_analysis = EvidenceAnalyzer().analyze(evidence)
    snippet = only(score_analysis(snippet_analysis))
    assert snippet.category == 'insufficient_evidence' and snippet.strength_score == 0
    assert snippet.insufficient_evidence_ids
    assert snippet.contributions[0].content_origin == 'search_snippet'
    page = only(score_analysis(make_result([{'url': 'https://page.example/a'}])))
    assert page.category == 'tends_to_support' and page.supporting_weight > snippet.supporting_weight


def test_tc5_partial_retrieval_cannot_reach_strong_category():
    result = only(score_analysis(make_result([
        {'url': 'https://one.example/a'}, {'url': 'https://two.example/a'}], status='partial')))
    assert result.category == 'tends_to_support'
    assert result.coverage.retrieval_status == 'partial'
    assert 'retrieval_partial' in result.uncertainty

    analysis = make_result([{'url': 'https://one.example/a'}, {'url': 'https://two.example/a'}])
    item = analysis.claims[0]
    missing_attempts = replace(item, evidence=replace(item.evidence, attempts=()))
    no_trace = only(score_analysis(replace(analysis, claims=(missing_attempts,))))
    assert no_trace.category == 'tends_to_support'
    assert 'retrieval_attempts_missing' in no_trace.uncertainty


def test_tc5_provider_rank_score_domain_name_and_publication_date_do_not_change_strength():
    ordinary = only(score_analysis(make_result([{'url': 'https://one.example/a'}])))
    decorated = only(score_analysis(make_result([{'url': 'https://one.example/a', 'provider_score': 1.0,
        'provider_rank': 1, 'title': 'Highly reputable official source', 'published_date': '2025-01-01'}])))
    assert (ordinary.category, ordinary.strength_score, ordinary.supporting_weight) == (
        decorated.category, decorated.strength_score, decorated.supporting_weight)


def test_tc5_conflicting_publication_dates_are_reported_without_score_bonus():
    from dataclasses import replace

    analysis = make_result([{'url': 'https://dated.example/a', 'published_date': '2025-01-01'}])
    baseline = only(score_analysis(analysis))
    claim_assessment = analysis.claims[0]
    assessment = claim_assessment.assessments[0]
    candidate = assessment.candidate
    first = replace(candidate.primary, hit=replace(candidate.primary.hit, published_date='2024-01-01'))
    second = replace(candidate.primary, hit=replace(candidate.primary.hit, published_date='2025-01-01'))
    candidate = replace(candidate, primary=first, observations=(first, second),
                        warnings=('multiple_provider_date_values',))
    assessment = replace(assessment, candidate=candidate)
    claim_assessment = replace(claim_assessment, assessments=(assessment,))
    scored = only(score_analysis(replace(analysis, claims=(claim_assessment,))))
    assert scored.strength_score == baseline.strength_score
    assert 'multiple_provider_date_values' in scored.contributions[0].warnings
    assert any('date' in reason for reason in scored.uncertainty)


def test_tc6_low_relevance_missing_metadata_and_date_conflicts_are_visible_not_bonus():
    context = enrich_claims(extract_claims(preprocess_text(CLAIM)))
    weak_hit = SearchHit('https://weak.example/a', title='x', snippet='y', language=None,
                         published_date='2024-01-01')
    evidence = EvidenceRetriever(Provider((weak_hit,))).retrieve(context)
    source = SourceContent(weak_hit.url, weak_hit.url, 'ok', CLAIM, datetime.now(timezone.utc))
    from app.services.evidence_analysis import AnalysisResult, CandidateAssessment, ClaimAssessment
    item = evidence.claims[0]
    candidate = item.candidates[0]
    observation = candidate.primary
    assessment = CandidateAssessment(item.context.claim.claim_id, candidate, 'supports', 'direct_matching_statement',
        'Direct match.', (), 'fetched_page', CLAIM, observation, source, item.context.claim.language, 'en',
        datetime.now(timezone.utc), ())
    analysis = AnalysisResult(evidence, (ClaimAssessment(item, (assessment,)),), 1)
    result = only(score_analysis(analysis))
    assert result.category == 'insufficient_evidence'
    assert result.contributions[0].reason == 'below_minimum_relevance'
    assert 'missing_source_language' in result.contributions[0].warnings


def test_tc7_multilingual_claims_are_aggregated_without_translation():
    examples = [
        ('The laboratory is in Paris.', 'en'),
        ('Le laboratoire est à Paris.', 'fr'),
        ('تقع الجامعة في باريس۔', 'ar'),
    ]
    for text, language in examples:
        result = only(score_analysis(make_result([{'url': 'https://source.example/a',
                                                   'body': text}], text=text)))
        assert result.claim.language == language
        assert result.category == 'tends_to_support'
        assert result.claim.text == text
    unsupported = score_analysis(make_result([{'url': 'https://source.example/a',
        'body': 'Das Labor ist in Paris.'}], text='Das Labor ist in Paris.'))
    assert not unsupported.claims
    skipped, = unsupported.analysis.evidence.context.extraction.skipped
    assert skipped.reason == 'unsupported_language' and skipped.language == 'de'


def test_tc6_repeated_calls_are_deterministic_except_upstream_timestamps():
    analysis = make_result([{'url': 'https://one.example/a'}, {'url': 'https://two.example/a'}])
    first, second = only(score_analysis(analysis)), only(score_analysis(analysis))
    assert first.category == second.category
    assert first.strength_score == second.strength_score
    assert first.contributions == second.contributions
    assert first.reasons == second.reasons and first.uncertainty == second.uncertainty
    assert -100 <= first.strength_score <= 100
