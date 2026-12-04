"""Build bounded web queries from exact Step 3/4 wording, without translation."""

import re
from dataclasses import dataclass

from app.services.claim_language import SUPPORTED
from app.services.entity_context import ClaimContext

QUERY_LANGUAGES = SUPPORTED | {'mixed'}
ENTITY_KINDS = frozenset({'person', 'organization', 'country', 'location', 'named_entity'})
MAX_QUERY_LENGTH = 380
_WORD = re.compile(r'[^\W_]+')
_TRIM = ' .!?؟۔…؛;،,«»“”\u200e\u200f'


@dataclass(frozen=True)
class SearchQuery:
    text: str
    language: str
    strategy: str


def _bounded(text: str) -> str:
    text = ' '.join(text.split()).strip(_TRIM)
    if len(text) <= MAX_QUERY_LENGTH:
        return text
    prefix = text[:MAX_QUERY_LENGTH]
    return (prefix.rsplit(' ', 1)[0] if ' ' in prefix else prefix).rstrip(_TRIM)


def generate_queries(context: ClaimContext) -> tuple[SearchQuery, ...]:
    """Return up to two queries; never use text from sibling claims or guessed values."""
    claim = context.claim
    if claim.language not in QUERY_LANGUAGES:
        return ()
    original = _bounded(claim.text)
    if not _WORD.search(original):
        return ()

    queries = [SearchQuery(original, claim.language, 'claim_text')]
    spans = {annotation.span for annotation in context.annotations}
    spans.update(context.qualifiers)
    for relation in context.relations:
        spans.update(span for span in (relation.subject, relation.action, relation.object) if span)
        spans.update(relation.qualifiers)

    # Keep exact wording, including overlaps, but emit each covered character once.
    fragments: list[tuple[int, int]] = []
    for span in sorted(spans, key=lambda s: (s.char_start, -s.char_end)):
        start, end = span.char_start - claim.char_start, span.char_end - claim.char_start
        if not 0 <= start < end <= len(claim.text) or claim.text[start:end] != span.text:
            continue
        if fragments and start <= fragments[-1][1]:
            fragments[-1] = (fragments[-1][0], max(fragments[-1][1], end))
        else:
            fragments.append((start, end))
    focused = _bounded(' '.join(claim.text[start:end] for start, end in fragments))
    if len(fragments) >= 2 and _WORD.findall(focused.casefold()) != _WORD.findall(original.casefold()):
        queries.append(SearchQuery(focused, claim.language, 'context_spans'))
    return tuple(queries)
