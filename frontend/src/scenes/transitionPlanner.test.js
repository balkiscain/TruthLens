import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createTransitionPlan, GLOBE_GATEWAY, sampleTransition, TRANSITION_MS } from './transitionPlanner.js';

test('every journey between different scenes passes through Earth', () => {
  const plan = createTransitionPlan('historical_expedition', 'observatory');
  assert.deepEqual(plan.phases.map((phase) => phase.id), ['depart', 'gateway', 'arrive']);
  assert.equal(plan.phases[1].sceneId, GLOBE_GATEWAY);
  assert.equal(plan.duration, TRANSITION_MS);
});

test('transition samples are bounded and peak under the atmospheric veil', () => {
  const plan = createTransitionPlan('globe_exploration', 'ocean');
  assert.equal(sampleTransition(plan, -1).veilOpacity, 0);
  assert.equal(sampleTransition(plan, 2).phase.id, 'arrive');
  assert.ok(sampleTransition(plan, 0.5).veilOpacity > 0.8);
  assert.ok(sampleTransition(plan, 1).veilOpacity < 0.000001);
});

test('reduced motion and same-scene selection are immediate', () => {
  assert.equal(createTransitionPlan('ocean', 'library', { reducedMotion: true }).duration, 0);
  assert.equal(createTransitionPlan('ocean', 'ocean').duration, 0);
});

test('destination and source order are preserved for sequential journeys', () => {
  const scenes = ['historical_expedition', 'observatory', 'ocean'];
  for (let index = 1; index < scenes.length; index += 1) {
    const plan = createTransitionPlan(scenes[index - 1], scenes[index]);
    assert.equal(plan.from, scenes[index - 1]);
    assert.equal(plan.to, scenes[index]);
  }
});
