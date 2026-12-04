import { test } from 'node:test';
import assert from 'node:assert/strict';
import { DWELL_MS, buildJourney, createJourneyState, journeyReducer } from './journeyEngine.js';

const claim = (id, start, category) => ({
  claim: { claim_id: id, char_start: start, text: `claim ${id}` },
  category,
});
const cat = (primary, secondary = []) => ({ primary, secondary, confidence: 0.7 });

test('no claims produces no journey', () => {
  assert.deepEqual(buildJourney({ claims: [] }), []);
  assert.deepEqual(buildJourney(null), []);
});

test('stops follow text order and end with the results stop', () => {
  const response = {
    claims: [
      claim('c1', 0, cat('marine_biology')),
      claim('c2', 40, cat('history')),
      claim('c3', 80, cat('marine_biology')),
    ],
  };
  const stops = buildJourney(response);
  assert.deepEqual(stops.map((s) => s.category), ['marine_biology', 'history', null]);
  assert.deepEqual(stops[0].claimIds, ['c1', 'c3']);
  assert.equal(stops[stops.length - 1].kind, 'results');
  assert.equal(stops[stops.length - 1].sceneId, 'globe_exploration');
  assert.deepEqual(stops[stops.length - 1].claimIds, ['c1', 'c2', 'c3']);
});

test('claims with several categories appear in each stop without losing IDs', () => {
  const response = {
    claims: [claim('c1', 0, cat('technology', ['science']))],
  };
  const stops = buildJourney(response);
  assert.deepEqual(stops.map((s) => s.category), ['technology', 'science', null]);
  assert.deepEqual(stops[1].claimIds, ['c1']);
});

test('ambiguous claims use lexicon candidates as stops, not an invented category', () => {
  const response = {
    claims: [claim('c1', 0, { primary: 'other', secondary: ['history', 'astronomy'], confidence: 0.1 })],
  };
  const stops = buildJourney(response);
  assert.deepEqual(stops.map((s) => s.category), ['history', 'astronomy', null]);
});

test('ambiguous claim without candidates goes to neutral general research', () => {
  const stops = buildJourney({ claims: [claim('c1', 0, { primary: 'other', secondary: [], confidence: 0 })] });
  assert.equal(stops[0].category, 'other');
  assert.equal(stops[0].sceneId, 'neutral_research');
});

test('missing category is treated as other', () => {
  const stops = buildJourney({ claims: [claim('c1', 0, undefined)] });
  assert.equal(stops[0].category, 'other');
});

test('reducer: pause, resume, skip, revisit and select', () => {
  const stops = buildJourney({
    claims: [claim('a', 0, cat('history')), claim('b', 20, cat('ocean_wrong_but_unknown')), claim('c', 40, cat('sports'))],
  });
  let state = createJourneyState(stops);
  assert.equal(state.playing, true);
  assert.equal(state.index, 0);

  state = journeyReducer(state, { type: 'pause' });
  assert.equal(state.playing, false);
  state = journeyReducer(state, { type: 'advance' });
  assert.equal(state.index, 0, 'paused journey must not auto-advance');

  state = journeyReducer(state, { type: 'resume' });
  assert.equal(state.playing, true);
  state = journeyReducer(state, { type: 'advance' });
  assert.equal(state.index, 1);

  state = journeyReducer(state, { type: 'next' });
  assert.equal(state.index, 2);
  assert.equal(state.playing, false, 'manual navigation pauses auto-play');

  state = journeyReducer(state, { type: 'previous' });
  assert.equal(state.index, 1, 'revisit previous stop');

  state = journeyReducer(state, { type: 'select', position: 0 });
  assert.equal(state.index, 0);
});

test('reaching the results stop completes the journey and stops auto-play', () => {
  const stops = buildJourney({ claims: [claim('a', 0, cat('history'))] });
  let state = createJourneyState(stops);
  assert.equal(state.complete, false);
  state = journeyReducer(state, { type: 'advance' });
  assert.equal(state.index, stops.length - 1);
  assert.equal(state.complete, true);
  assert.equal(state.playing, false);
});

test('next and previous clamp at the ends', () => {
  const stops = buildJourney({ claims: [claim('a', 0, cat('history'))] });
  let state = createJourneyState(stops);
  state = journeyReducer(state, { type: 'previous' });
  assert.equal(state.index, 0);
  state = journeyReducer(state, { type: 'select', position: 99 });
  assert.equal(state.index, stops.length - 1);
  state = journeyReducer(state, { type: 'resume' });
  assert.equal(state.playing, false, 'cannot resume past the results stop');
});

test('reset loads stops even when the previous state had none (regression)', () => {
  const empty = createJourneyState([]);
  const stops = buildJourney({ claims: [claim('a', 0, cat('history'))] });
  const state = journeyReducer(empty, { type: 'reset', stops });
  assert.equal(state.stops.length, stops.length);
  assert.equal(state.index, 0);
});

test('dwell time is a positive bounded value', () => {
  assert.ok(DWELL_MS >= 3000 && DWELL_MS <= 15000);
});
