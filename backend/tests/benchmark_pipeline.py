"""Local Step 9 benchmark: offline fake search, no fetch, templates only. Excludes network and LLM time.

Run from the backend directory: python -m tests.benchmark_pipeline
"""

from __future__ import annotations

import statistics
import time
import tracemalloc

from app.services.analysis_pipeline import AnalysisPipeline
from app.services.evidence_analysis import EvidenceAnalyzer
from app.services.evidence_retrieval import EvidenceRetriever
from app.services.explanations import ExplanationService
from app.services.search_provider import SearchHit, SearchResponse

TEXT = ('Scientists discovered a new battery technology in 2025. '
        'It can charge a phone in five seconds. '
        'The battery can last for ten years.')
HIT = SearchHit(url='https://example.org/battery', title='New battery',
                snippet='Scientists discovered a new battery technology in 2025 that charges a phone in five seconds.',
                published_date='2025-03-01', language='en')
ITERATIONS = 300


class _LocalSearch:
    name = 'benchmark'

    def search(self, query, *, limit):
        return SearchResponse((HIT,))


def main() -> None:
    pipeline = AnalysisPipeline(retriever=EvidenceRetriever(_LocalSearch()),
                                analyzer=EvidenceAnalyzer(),
                                explainer=ExplanationService())
    samples = []
    claims = 0
    for _ in range(ITERATIONS):
        started = time.perf_counter()
        result = pipeline.run(TEXT)
        samples.append((time.perf_counter() - started) * 1000)
        claims = len(result.claims)
    samples.sort()
    p95 = samples[int(0.95 * (len(samples) - 1))]

    tracemalloc.start()
    pipeline.run(TEXT)
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    print(f'offline pipeline; {ITERATIONS} iterations; claims={claims}')
    print(f'median={statistics.median(samples):.4f} ms; p95={p95:.4f} ms; peak_traced={peak / 1024:.1f} KiB')
    print('Local microbenchmark only; excludes network, LLM, and process RSS.')


if __name__ == '__main__':
    main()
