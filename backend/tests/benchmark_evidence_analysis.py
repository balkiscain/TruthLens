"""Run from backend: python -m tests.benchmark_evidence_analysis (no network)."""

from datetime import datetime, timezone
from statistics import median
from time import perf_counter
import tracemalloc

from app.services.claim_extractor import extract_claims
from app.services.entity_context import enrich_claims
from app.services.evidence_analysis import EvidenceAnalyzer
from app.services.evidence_retrieval import EvidenceRetriever
from app.services.search_provider import SearchHit, SearchResponse
from app.services.source_acquisition import SourceContent
from app.services.source_text import extract_text
from app.services.text_preprocessor import preprocess_text


class _Provider:
    name = 'benchmark'

    def search(self, query, *, limit):
        return SearchResponse((SearchHit('https://example.org/report'),))


class _Fetcher:
    def __init__(self, html):
        self.html = html

    def fetch(self, url):
        media, text = extract_text('text/html; charset=utf-8', self.html)
        return SourceContent(url, url, 'ok', text, datetime.now(timezone.utc), media)


def main():
    statements = ('The laboratory is in Paris.', 'Le laboratoire est à Paris.', 'البطارية تدوم ١٠ سنوات۔')
    evidence = EvidenceRetriever(_Provider()).retrieve(enrich_claims(extract_claims(preprocess_text(' '.join(statements)))))
    html = ('<article>' + '<p>Methods and observations were recorded in the field notebook.</p>' * 128
            + ''.join(f'<p>{text}</p>' for text in statements) + '</article>').encode()
    analyzer = EvidenceAnalyzer(_Fetcher(html))
    initial = analyzer.analyze(evidence)
    assert [claim.assessments[0].assessment for claim in initial.claims] == ['supports'] * 3
    samples = []
    for _ in range(100):
        start = perf_counter()
        analyzer.analyze(evidence)
        samples.append((perf_counter() - start) * 1000)
    tracemalloc.start()
    analyzer.analyze(evidence)
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    print(f'{len(html)} bytes; 3 assessments; median {median(samples):.3f} ms; '
          f'p95 {sorted(samples)[94]:.3f} ms; peak traced Python allocations {peak / 1024:.1f} KiB')


if __name__ == '__main__':
    main()
