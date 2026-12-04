import { test } from 'node:test';
import assert from 'node:assert/strict';
import * as THREE from 'three';
import { CATEGORY_SCENES, resolveScene } from './sceneRegistry.js';
import { buildEnvironment, ENVIRONMENT_BUILDERS, SOLAR_SCENE_ID } from './environments/index.js';

test('every taxonomy category resolves to a distinct registered 3D destination', () => {
  for (const [category, sceneId] of Object.entries(CATEGORY_SCENES)) {
    const scene = resolveScene(sceneId);
    assert.equal(scene.implemented, true, category);
    assert.equal(scene.engine, 'shared-three', category);
    if (sceneId !== 'globe_exploration') {
      assert.ok(ENVIRONMENT_BUILDERS[sceneId], `missing factory for ${category}`);
    }
  }
});

test('all environment factories build, animate and dispose without WebGL', () => {
  for (const [sceneId, builder] of Object.entries(ENVIRONMENT_BUILDERS)) {
    const environment = builder({ earthTexture: null });
    assert.ok(environment.group instanceof THREE.Group, sceneId);
    assert.ok(Number.isFinite(environment.camera.x), sceneId);
    assert.doesNotThrow(() => environment.update(0.016, 1), sceneId);
    environment.dispose();
    environment.dispose();
    assert.equal(environment.group.children.length, 0, `${sceneId} was not cleared`);
  }
});

test('unknown scene IDs use the real solar-system fallback', () => {
  const environment = buildEnvironment('not_a_scene');
  assert.equal(environment.id, 'solar_system');
  assert.equal(resolveScene('not_a_scene').id, SOLAR_SCENE_ID);
  environment.dispose();
});

test('Earth remains owned by the original globe', () => {
  assert.equal(buildEnvironment('globe_exploration'), null);
});

test('solar system has eight independently orbiting 3D planets and the Sun', () => {
  const environment = buildEnvironment(SOLAR_SCENE_ID);
  const names = [];
  environment.group.traverse((object) => names.push(object.name));
  for (const name of ['Sun', 'Mercury', 'Venus', 'Earth', 'Mars', 'Jupiter', 'Saturn', 'Uranus', 'Neptune']) {
    assert.ok(names.includes(name), name);
  }
  const earth = environment.group.getObjectByName('Earth');
  const pivot = earth.parent;
  const before = pivot.rotation.y;
  environment.update(0.5, 1);
  assert.ok(pivot.rotation.y > before);
  assert.equal(environment.starfield, true);
  environment.dispose();
});

test('library contains instanced books and a turning page', () => {
  const environment = buildEnvironment('library');
  let instancedBooks = 0;
  environment.group.traverse((object) => { if (object.isInstancedMesh) instancedBooks += 1; });
  assert.ok(instancedBooks >= 4);
  const page = environment.group.getObjectByName('Turning page');
  environment.update(0.016, 4.5);
  assert.ok(page.rotation.z > 0 && page.rotation.z <= Math.PI);
  environment.dispose();
});

test('ocean animates sixteen fish and rising particles', () => {
  const environment = buildEnvironment('ocean');
  const fish = [];
  environment.group.traverse((object) => { if (object.name === 'Fish') fish.push(object); });
  assert.equal(fish.length, 16);
  const before = fish[0].position.x;
  environment.update(0.5, 1);
  assert.notEqual(fish[0].position.x, before);
  assert.ok(environment.fog instanceof THREE.FogExp2);
  environment.dispose();
});
