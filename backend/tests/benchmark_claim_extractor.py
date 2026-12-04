"""Run from backend/: python -m tests.benchmark_claim_extractor."""

from collections import Counter
from statistics import median
from time import perf_counter
import platform
import tracemalloc

_STARTED = perf_counter()
from app.services.claim_extractor import extract_claims
from app.services.text_preprocessor import preprocess_text
_IMPORT_MS = (perf_counter() - _STARTED) * 1000

from tests.claim_examples import EXAMPLES


def benchmark(label: str, text: str) -> None:
    pre = preprocess_text(text)
    extract_claims(pre)
    samples = []
    for _ in range(100):
        start = perf_counter()
        extract_claims(pre)
        samples.append((perf_counter() - start) * 1000)
    tracemalloc.start()
    result = extract_claims(pre)
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    print(f'{label}: {len(text)} chars, {result.stats.extracted} claims, '
          f'median={median(samples):.3f} ms, p95={sorted(samples)[94]:.3f} ms, '
          f'peak traced Python allocations={peak / 1024:.1f} KiB')


def fixture_scores() -> None:
    expected = Counter()
    predicted = Counter()
    for case, text, claims, _ in EXAMPLES:
        result = extract_claims(preprocess_text(text))
        expected.update((case, lang, claim) for lang, claim in claims)
        predicted.update((case, claim.language, claim.text) for claim in result.claims)
    matched = expected & predicted
    for lang in ('en', 'fr', 'ar'):
        gold, found, correct = (sum(n for key, n in count.items() if key[1] == lang)
                                for count in (expected, predicted, matched))
        print(f'{lang} fixtures: exact-match precision={correct}/{found}, recall={correct}/{gold}')


def main() -> None:
    print(f'{platform.system()} {platform.machine()}, Python {platform.python_version()}')
    print(f'Cold service imports: {_IMPORT_MS:.3f} ms; no model to initialize.')
    en = 'The station recorded 300 visitors in 2025.'
    fr = 'Les ventes ont augmenté de 12,5 % en 2025.'
    ar = 'بلغت المبيعات ١٢٫٥٪ في ٢٠٢٥.'
    for lang, text in (('EN', en), ('FR', fr), ('MSA', ar), ('Mixed', f'{en} {fr} {ar}')):
        benchmark(lang, text)
    # Distinct data exercise near-duplicate tracking instead of the cheap duplicate path.
    large = ' '.join(f'{en.replace("300", str(i))} {fr} {ar}' for i in range(1, 160))
    benchmark('Mixed 10k', large[:10_000])
    fixture_scores()


if __name__ == '__main__':
    main()
