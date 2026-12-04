/**
 * Journey timeline: stops, progress, pause/resume, skip, revisit and the claims per stop.
 * Every stop is selectable at any time, so results never wait for the animation.
 */
export default function JourneyTimeline({ journey, claimsById }) {
  const { state, activeStop, pause, resume, next, previous, select } = journey;
  const last = state.stops.length - 1;
  const { index, playing } = state;

  return (
    <nav className="journey" aria-label="Investigation journey">
      <p className="journey__progress">
        Stop {index + 1} of {state.stops.length}
        {state.complete ? ' · complete' : playing ? ' · auto-playing' : ' · paused'}
      </p>

      <ol className="timeline">
        {state.stops.map((stop, position) => (
          <li key={stop.id}>
            <button
              type="button"
              className={`timeline__stop${position === index ? ' is-active' : ''}${position < index ? ' is-visited' : ''}`}
              onClick={() => select(position)}
              aria-current={position === index ? 'step' : undefined}
            >
              <span className="timeline__index">{position + 1}</span>
              <span className="timeline__label">{stop.label}</span>
              <span className="timeline__count">{stop.claimIds.length}</span>
            </button>
          </li>
        ))}
      </ol>

      <div className="journey__controls" role="group" aria-label="Journey controls">
        <button type="button" onClick={playing ? pause : resume} disabled={index >= last && !playing}>
          {playing ? 'Pause' : 'Resume'}
        </button>
        <button type="button" onClick={previous} disabled={index === 0}>Previous</button>
        <button type="button" onClick={next} disabled={index >= last}>Skip</button>
      </div>

      {activeStop && (
        <div className="journey__active">
          <h3>{activeStop.kind === 'results' ? 'Final results' : activeStop.label}</h3>
          {activeStop.kind === 'results' ? (
            <p>All claims from this text, with their sources and assessments.</p>
          ) : (
            <ul>
              {activeStop.claimIds.map((id) => (
                <li key={id} dir="auto">{claimsById[id]?.claim.text ?? id}</li>
              ))}
            </ul>
          )}
        </div>
      )}
    </nav>
  );
}
