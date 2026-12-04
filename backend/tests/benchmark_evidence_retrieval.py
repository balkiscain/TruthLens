"""Run from backend/: python -m tests.benchmark_evidence_retrieval (no network)."""

import platform
from statistics import median
from time import perf_counter

from app.services.claim_extractor import extract_claims
from app.services.entity_context import enrich_claims
from app.services.evidence_queries import generate_queries
from app.services.evidence_retrieval import EvidenceRetriever
from app.services.search_provider import SearchHit, SearchResponse
from app.services.text_preprocessor import preprocess_text


class LocalProvider:
    name = 'benchmark-fixture'
    response = SearchResponse(tuple(SearchHit(
        f'https://example.org/report?id={i}&utm_source=fixture',
        'MIT recorded 100 tests in Paris', 'CNRS : rapport. سجلت جامعة القاهرة ١٠٠ اختبار.', '2025-03-11',
    ) for i in range(5)))

    def search(self, query, *, limit):
        return self.response


def measure(label, fn):
    fn()
    samples = []
    for _ in range(300):
        start = perf_counter()
        fn()
        samples.append((perf_counter() - start) * 1000)
    print(f'{label}: median={median(samples):.4f} ms; p95={sorted(samples)[284]:.4f} ms')


def main():
    text = ('The lab at MIT recorded 100 tests in Paris in 2025. '
            'Le CNRS a publié un rapport à Paris le 5 mars 2025. '
            'سجلت جامعة القاهرة ١٠٠ اختبار في ٢٠٢٥۔')
    ctx = enrich_claims(extract_claims(preprocess_text(text)))
    provider = LocalProvider()
    retriever = EvidenceRetriever(provider)
    result = retriever.retrieve(ctx)
    queries = tuple(q for claim in ctx.claims for q in generate_queries(claim))
    assert len(ctx.claims) == 3 and result.searches_attempted == len(queries)
    candidates = sum(len(claim.candidates) for claim in result.claims)
    print(f'{platform.system()} {platform.machine()}, Python {platform.python_version()}')
    print(f'{len(ctx.claims)} claims, {len(queries)} searches, 5 synthetic hits per search, {candidates} candidates')
    measure('Query generation alone', lambda: tuple(generate_queries(claim) for claim in ctx.claims))
    measure('Provider calls alone (returns prebuilt fixtures)', lambda: tuple(provider.search(q, limit=5) for q in queries))
    measure('Full local Step 5 (includes query generation and ranking)', lambda: retriever.retrieve(ctx))


if __name__ == '__main__':
    main()
