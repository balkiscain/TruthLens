import { useEffect, useMemo, useReducer } from 'react';
import { DWELL_MS, createJourneyState, journeyReducer } from './journeyEngine.js';

/** React binding for the JourneyEngine. Auto-advance pauses while the user is navigating. */
export function useJourney(stops) {
  const [state, dispatch] = useReducer(journeyReducer, stops, createJourneyState);

  useEffect(() => {
    dispatch({ type: 'reset', stops });
  }, [stops]);

  useEffect(() => {
    if (!state.playing) return undefined;
    const timer = window.setTimeout(() => dispatch({ type: 'advance' }), DWELL_MS);
    return () => window.clearTimeout(timer);
  }, [state.playing, state.index]);

  return useMemo(
    () => ({
      state,
      activeStop: state.stops[state.index] ?? null,
      pause: () => dispatch({ type: 'pause' }),
      resume: () => dispatch({ type: 'resume' }),
      next: () => dispatch({ type: 'next' }),
      previous: () => dispatch({ type: 'previous' }),
      select: (position) => dispatch({ type: 'select', position }),
    }),
    [state],
  );
}
