import { categoryLabel } from '../scenes/sceneRegistry.js';

const ASSESSMENT_LABELS = { supports: 'Supports', contradicts: 'Contradicts', insufficient: 'Insufficient' };
const SCORE_LABELS = {
  strongly_supports: 'Evidence strongly supports',
  tends_to_support: 'Evidence tends to support',
  mixed_or_conflicting: 'Evidence is mixed or conflicting',
  tends_to_contradict: 'Evidence tends to contradict',
  strongly_contradicts: 'Evidence strongly contradicts',
  insufficient_evidence: 'Insufficient evidence',
};
const ORIGIN_LABELS = {
  fetched_page: 'Fetched page text',
  search_snippet: 'Search snippet only',
  none: 'No content',
};

const humanize = (value) => String(value ?? '').replace(/_/g, ' ');
const warningText = {
  ambiguous_reference: 'This claim has an ambiguous reference.',
  needs_review: 'This claim needs closer review.',
  possible_duplicate: 'A similar claim also appears in the text.',
};

function EvidenceItem({ item }) {
  const finalDiffers = item.final_url && item.final_url !== item.original_url;
  return (
    <li className={`evidence evidence--${item.assessment}`}>
      <div className="evidence__head">
        <span className={`badge badge--${item.assessment}`}>{ASSESSMENT_LABELS[item.assessment] ?? humanize(item.assessment)}</span>
        <span className="evidence__origin">{ORIGIN_LABELS[item.content_origin] ?? humanize(item.content_origin)}</span>
      </div>
      <a className="evidence__title" href={item.original_url} target="_blank" rel="noopener noreferrer" dir="auto">
        {item.title || item.original_url}
      </a>
      <div className="evidence__meta">
        <span>{item.domain}</span>
        {item.publication_date && <span>Published {item.publication_date}</span>}
        {!item.publication_date && <span>Publication date unknown</span>}
      </div>
      {finalDiffers && <p className="evidence__note">Redirected to {item.final_url}</p>}
      {item.explanation && <p className="evidence__explanation" dir="auto">{item.explanation}</p>}
      {item.excerpts?.map((excerpt, index) => (
        <blockquote key={`${item.evidence_id}-${index}`} className="evidence__excerpt" dir="auto" lang={item.passage_language || undefined}>
          {excerpt}
        </blockquote>
      ))}
      {item.warnings?.length > 0 && <Warnings items={item.warnings} />}
      <p className="evidence__id">Evidence ID {item.evidence_id}</p>
    </li>
  );
}

function Warnings({ items }) {
  return (
    <ul className="warnings">
      {items.map((warning) => (
        <li key={warning}>{warningText[warning] || 'Some source details are uncertain or unavailable.'}</li>
      ))}
    </ul>
  );
}

function ExplanationBlock({ explanation }) {
  return (
    <div className="explanation">
      <p className="explanation__summary" dir="auto">{explanation.summary}</p>
      {explanation.supporting?.length > 0 && <List title="Supporting" items={explanation.supporting} />}
      {explanation.contradicting?.length > 0 && <List title="Contradicting" items={explanation.contradicting} />}
      {explanation.limitations?.length > 0 && <List title="Source limitations" items={explanation.limitations} />}
      {explanation.uncertainties?.length > 0 && <List title="Remaining uncertainty" items={explanation.uncertainties} />}
      <p className="explanation__meta">
        Explanation source: {explanation.source === 'llm' ? 'language model, grounded on the evidence above' : 'deterministic template'}
      </p>
    </div>
  );
}

function List({ title, items }) {
  return (
    <div className="explanation__list">
      <h4>{title}</h4>
      <ul>
        {items.map((item, index) => (
          <li key={`${title}-${index}`} dir="auto">{item.replace(/\s*\(status:\s*[^)]+\)/gi, '')}</li>
        ))}
      </ul>
    </div>
  );
}

/** One claim with its routing category, retrieval status, evidence, score and explanation. */
export default function ClaimCard({ item }) {
  const { claim, category, score, evidence = [], explanation } = item;
  const secondary = category?.secondary ?? [];
  return (
    <article className="claim-card" aria-label={`Claim ${claim.claim_id}`}>
      <header className="claim-card__head">
        <p className="claim-card__text" dir="auto" lang={claim.language || undefined}>{claim.text}</p>
        <div className="claim-card__badges">
          {category && (
            <span className="badge badge--category" title="Visual routing only. Not a truth signal.">
              {categoryLabel(category.primary)}
              {secondary.length > 0 && ` + ${secondary.map(categoryLabel).join(', ')}`}
            </span>
          )}
          {score && (
            <span className="badge badge--score" title="Evidence-strength score. Not a probability.">
              {SCORE_LABELS[score.category] ?? humanize(score.category)}
            </span>
          )}
        </div>
      </header>

      {score && (
        <p className="claim-card__score">
          Strength {score.strength_score} · {evidence.length} assessed source{evidence.length === 1 ? '' : 's'}
          {score.coverage ? ` from ${score.coverage.independent_domains} domain(s)` : ''}. This describes the retrieved
          sources, not the probability that the claim is true.
        </p>
      )}

      {explanation && <ExplanationBlock explanation={explanation} />}

      {evidence.length > 0 ? (
        <ul className="evidence-list">
          {evidence.map((item) => (
            <EvidenceItem key={item.evidence_id} item={item} />
          ))}
        </ul>
      ) : (
        <p className="claim-card__empty">No evidence was retrieved for this claim.</p>
      )}

      {item.claim.flags?.length > 0 && <Warnings items={item.claim.flags} />}
    </article>
  );
}
