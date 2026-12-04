import ClaimCard from './ClaimCard.jsx';

const WARNING_MESSAGES = {
  retrieval_unavailable: 'Source search is unavailable; evidence may be missing.',
  search_not_configured: 'Source search is not configured. No evidence does not mean the claim is false.',
  llm_not_configured: 'Explanations are generated without the optional language model.',
};
const warningMessage = (warning) => WARNING_MESSAGES[warning] || 'Some information could not be checked; results may be incomplete.';

/**
 * Results for the active journey stop (or all claims). The backend response is shown as
 * received; nothing is fabricated when a stage is missing.
 */
export default function ResultsPanel({ result, claimIds, stopLabel, busy, followJourney, onToggleFollow }) {
  return (
    <section className="results" aria-label="Analysis results">
      <header className="results__header">
        <h2>Results</h2>
        {result && (
          <button type="button" className="results__toggle" onClick={onToggleFollow} aria-pressed={!followJourney}>
            {followJourney ? 'Show all results' : 'Follow journey'}
          </button>
        )}
      </header>

      {busy && <p className="results__empty">Analysis in progress. Results appear here when it finishes.</p>}
      {!busy && !result && (
        <p className="results__empty">No analysis yet. Submit text to see its claims, sources and explanations here.</p>
      )}

      {!busy && result && (
        <>
          <p className="results__stop">
            {claimIds ? `Showing: ${stopLabel}` : 'Showing: all claims'}
          </p>
          {result.warnings?.length > 0 && (
            <ul className="warnings warnings--pipeline" aria-label="Pipeline warnings">
              {result.warnings.map((warning) => (
                <li key={warning}>{warningMessage(warning)}</li>
              ))}
            </ul>
          )}
          {result.claims.length === 0 && (
            <p className="results__empty">No factual claims were found in this text.</p>
          )}
          {result.claims
            .filter((item) => !claimIds || claimIds.includes(item.claim.claim_id))
            .map((item) => (
              <ClaimCard key={item.claim.claim_id} item={item} />
            ))}
          {result.disclaimer && <p className="results__disclaimer">{result.disclaimer}</p>}
        </>
      )}
    </section>
  );
}
