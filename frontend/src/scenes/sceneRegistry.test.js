import { test } from 'node:test';
import assert from 'node:assert/strict';
import { CATEGORY_LABELS, CATEGORY_SCENES, SCENES, sceneForCategory } from './sceneRegistry.js';

const BACKEND_TAXONOMY = [
  'literature', 'history', 'marine_biology', 'biology', 'aerospace', 'astronomy', 'gastronomy',
  'science', 'technology', 'medicine', 'geography', 'economics', 'sports', 'art', 'other',
];

test('every backend category has a label and a registered scene', () => {
  for (const category of BACKEND_TAXONOMY) {
    assert.ok(CATEGORY_LABELS[category], `label missing for ${category}`);
    assert.ok(SCENES[CATEGORY_SCENES[category]], `scene missing for ${category}`);
  }
});

test('documented mappings resolve to their scenes', () => {
  assert.equal(sceneForCategory('literature').id, 'library');
  assert.equal(sceneForCategory('marine_biology').id, 'ocean');
  assert.equal(sceneForCategory('geography').id, 'globe_exploration');
  assert.equal(sceneForCategory('other').id, 'neutral_research');
});

test('unknown, missing and prototype-named categories fall back to neutral_research', () => {
  for (const value of ['unknown_category', '', undefined, null, 'constructor', '__proto__']) {
    assert.equal(sceneForCategory(value).id, 'neutral_research', `value=${String(value)}`);
  }
});

test('all destinations are implemented by the shared Three.js engine', () => {
  for (const scene of Object.values(SCENES)) {
    assert.equal(scene.implemented, true);
    assert.equal(scene.engine, 'shared-three');
  }
  assert.equal(SCENES.ocean.mode, '3d');
  assert.equal(SCENES.neutral_research.label, 'Solar system');
  assert.equal(SCENES.laboratory.detail, 'procedural');
});
