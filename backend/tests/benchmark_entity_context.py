"""Run from backend/: python -m tests.benchmark_entity_context."""

from statistics import median
from time import perf_counter
import platform
import tracemalloc

from app.services.claim_extractor import extract_claims
from app.services.text_preprocessor import preprocess_text

_started = perf_counter()
from app.services.entity_context import enrich_claims
_import_ms = (perf_counter() - _started) * 1000


def benchmark(label: str, raw: str) -> None:
    preprocessed = preprocess_text(raw)
    extraction = extract_claims(preprocessed)
    if not extraction.claims:
        raise RuntimeError(f'{label}: benchmark has no extracted claims')
    enrich_claims(extraction)
    samples = []
    for _ in range(100):
        start = perf_counter()
        enrich_claims(extraction)
        samples.append((perf_counter() - start) * 1000)
    tracemalloc.start()
    result = enrich_claims(extraction)
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    print(f'{label}: {len(preprocessed.normalized_text)} chars, {len(result.claims)} claims, '
          f'median={median(samples):.3f} ms, p95={sorted(samples)[94]:.3f} ms, '
          f'peak traced allocations={peak / 1024:.1f} KiB')


def main() -> None:
    print(f'{platform.system()} {platform.machine()}, Python {platform.python_version()}')
    print(f'Step 4 import after Steps 2/3: {_import_ms:.3f} ms; no model initialization.')
    en = 'The lab at MIT recorded 100 tests in Paris in 2025.'
    fr = 'Les ventes du CNRS ont augmenté de 12,5 % en 2025.'
    ar = 'سجلت جامعة القاهرة ١٠٠ اختبار في ٢٠٢٥۔'
    benchmark('EN', en)
    benchmark('FR', fr)
    benchmark('MSA', ar)
    benchmark('Mixed', f'{en} {fr} {ar}')
    large = ' '.join(f'{en.replace("100", str(i))} {fr.replace("12,5", f"{i},5")} '
                     f'{ar.replace("١٠٠", str(i))}' for i in range(100, 200))
    benchmark('Mixed 10k', large[:10_000])


if __name__ == '__main__':
    main()
