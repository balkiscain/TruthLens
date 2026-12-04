"""Offline explanation microbenchmark; run from backend with python -m tests.benchmark_explanations."""

from statistics import median
from time import perf_counter
import tracemalloc

from tests.test_explanations import MIXED, score
from app.services.explanations import ExplanationService

_LANGUAGES = ('en', 'fr', 'ar')


def main():
    scoring = score(MIXED)
    samples = []
    tracemalloc.start()
    for index in range(1500):
        start = perf_counter()
        ExplanationService().explain(scoring, language=_LANGUAGES[index % 3])
        samples.append((perf_counter() - start) * 1000)
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    ordered = sorted(samples)
    print(f'templates only; 1500 iterations; claims={len(scoring.claims)}; contributions='
          f'{len(scoring.claims[0].contributions)}; languages en/fr/ar')
    print(f'median={median(samples):.4f} ms; p95={ordered[int(len(ordered) * 0.95) - 1]:.4f} ms; '
          f'peak_traced={peak / 1024:.1f} KiB')
    print('Local microbenchmark only; excludes the LLM path, retrieval, network and process RSS.')


if __name__ == '__main__':
    main()
