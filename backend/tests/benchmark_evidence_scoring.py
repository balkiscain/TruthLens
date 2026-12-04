"""Offline scoring microbenchmark; run from backend with python -m tests.benchmark_evidence_scoring."""

from statistics import median
from time import perf_counter
import tracemalloc

from tests.test_evidence_scoring import make_result
from app.services.evidence_scoring import score_analysis


def main():
    analysis = make_result([
        {'url': 'https://one.example/report'},
        {'url': 'https://two.example/report'},
        {'url': 'https://three.example/report', 'body': 'The laboratory is not in Paris.'},
    ])
    samples = []
    tracemalloc.start()
    for _ in range(1000):
        start = perf_counter()
        score_analysis(analysis)
        samples.append((perf_counter() - start) * 1000)
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    ordered = sorted(samples)
    print(f'scorer only; 1000 iterations; claims={len(analysis.claims)}; candidates=3')
    print(f'median={median(samples):.4f} ms; p95={ordered[948]:.4f} ms; peak_traced={peak / 1024:.1f} KiB')
    print('Local microbenchmark only; excludes retrieval, network, source fetching and process RSS.')


if __name__ == '__main__':
    main()
