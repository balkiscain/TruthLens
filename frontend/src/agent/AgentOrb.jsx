import { useEffect, useRef, useState } from 'react';

/** Decorative orb. Clicking it gives a short reaction; state is shown through the status prop. */
export default function AgentOrb({ status }) {
  const [reacting, setReacting] = useState(false);
  const timerRef = useRef(null);

  useEffect(() => () => clearTimeout(timerRef.current), []);

  const react = () => {
    setReacting(false);
    // Restart the animation on repeated clicks.
    requestAnimationFrame(() => setReacting(true));
    clearTimeout(timerRef.current);
    timerRef.current = setTimeout(() => setReacting(false), 700);
  };

  return (
    <button
      type="button"
      className={`agent-orb agent-orb--${status}${reacting ? ' is-reacting' : ''}`}
      onClick={react}
      aria-label="TruthLens agent"
    >
      <span className="agent-orb__halo" aria-hidden="true" />
      <span className="agent-orb__ring" aria-hidden="true" />
      <span className="agent-orb__core" aria-hidden="true" />
    </button>
  );
}
