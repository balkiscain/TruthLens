/**
 * JourneyEngine (Phase 4): pure logic that turns a real /api/analyze response into
 * ordered stops. Stop order follows the text (first claim position). Claims keep their
 * original IDs; a claim may appear in several stops when it has several categories.
 */
import { categoryLabel, resolveScene, sceneForCategory } from '../scenes/sceneRegistry.js';

export const DWELL_MS = 6000;
export const RESULTS_STOP_ID = 'results';

function candidateCategories(category) {
  if (!category) return ['other'];
  const primary = category.primary ?? 'other';
  const secondary = Array.isArray(category.secondary) ? category.secondary : [];
  if (primary === 'other') return secondary.length ? [...new Set(secondary)] : ['other'];
  return [primary, ...new Set(secondary.filter((item) => item !== primary))];
}

/** Build stops from a response. Returns [] when there are no claims (no journey to show). */
export function buildJourney(response) {
  const claims = Array.isArray(response?.claims) ? response.claims : [];
  if (claims.length === 0) return [];

  const buckets = new Map();
  for (const item of claims) {
    const claimId = item.claim.claim_id;
    const position = item.claim.char_start ?? 0;
    for (const category of candidateCategories(item.category)) {
      const bucket = buckets.get(category) ?? { category, claimIds: [], firstPosition: Infinity };
      if (!bucket.claimIds.includes(claimId)) bucket.claimIds.push(claimId);
      bucket.firstPosition = Math.min(bucket.firstPosition, position);
      buckets.set(category, bucket);
    }
  }

  // Stable sort: categories at the same text position keep insertion order (primary first).
  const ordered = [...buckets.values()].sort((a, b) => a.firstPosition - b.firstPosition);

  const stops = ordered.map((bucket, position) => ({
    id: `stop-${position + 1}-${bucket.category}`,
    kind: 'stop',
    position,
    category: bucket.category,
    label: categoryLabel(bucket.category),
    sceneId: sceneForCategory(bucket.category).id,
    claimIds: bucket.claimIds,
  }));

  stops.push({
    id: RESULTS_STOP_ID,
    kind: 'results',
    position: stops.length,
    category: null,
    label: 'Final results',
    sceneId: resolveScene('globe_exploration').id,
    claimIds: claims.map((item) => item.claim.claim_id),
  });
  return stops;
}

export function createJourneyState(stops) {
  return { stops, index: 0, playing: stops.length > 1, complete: false };
}

/**
 * Reducer. Manual navigation (next, previous, select) pauses auto-play so the user stays
 * in control. Reaching the results stop completes the journey and stops auto-play.
 */
export function journeyReducer(state, action) {
  // Reset must work from an empty state too: the hook starts with no stops and loads them here.
  if (action.type === 'reset') return createJourneyState(action.stops);

  const last = state.stops.length - 1;
  if (last < 0) return state;

  const goTo = (position) => {
    const index = Math.max(0, Math.min(last, position));
    return { ...state, index, playing: false, complete: state.complete || index === last };
  };

  switch (action.type) {
    case 'reset':
      return createJourneyState(action.stops);
    case 'pause':
      return { ...state, playing: false };
    case 'resume':
      return state.index >= last ? state : { ...state, playing: true };
    case 'next':
      return goTo(state.index + 1);
    case 'previous':
      return goTo(state.index - 1);
    case 'select':
      return goTo(action.position);
    case 'advance': {
      if (!state.playing) return state;
      const index = Math.min(last, state.index + 1);
      return { ...state, index, playing: index < last, complete: state.complete || index === last };
    }
    default:
      return state;
  }
}
