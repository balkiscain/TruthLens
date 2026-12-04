import { createOceanEnvironment } from './ocean.js';
import { createLibraryEnvironment } from './library.js';
import { createSolarSystemEnvironment } from './solarSystem.js';
import { createDestinationEnvironment } from './destinations.js';

export const EARTH_SCENE_ID = 'globe_exploration';
export const SOLAR_SCENE_ID = 'neutral_research';

export const ENVIRONMENT_BUILDERS = Object.freeze({
  ocean: createOceanEnvironment,
  library: createLibraryEnvironment,
  neutral_research: createSolarSystemEnvironment,
  historical_expedition: (options) => createDestinationEnvironment('historical_expedition', options),
  space: (options) => createDestinationEnvironment('space', options),
  observatory: (options) => createDestinationEnvironment('observatory', options),
  kitchen: (options) => createDestinationEnvironment('kitchen', options),
  laboratory: (options) => createDestinationEnvironment('laboratory', options),
  medical_lab: (options) => createDestinationEnvironment('medical_lab', options),
  digital_lab: (options) => createDestinationEnvironment('digital_lab', options),
  financial_world: (options) => createDestinationEnvironment('financial_world', options),
  stadium: (options) => createDestinationEnvironment('stadium', options),
  art_studio: (options) => createDestinationEnvironment('art_studio', options),
});

export function isEarthScene(sceneId) {
  return sceneId === EARTH_SCENE_ID;
}

/** Returns null for Earth because the original globe remains mounted in the shared scene. */
export function buildEnvironment(sceneId, options = {}) {
  if (isEarthScene(sceneId)) return null;
  const builder = ENVIRONMENT_BUILDERS[sceneId] ?? ENVIRONMENT_BUILDERS[SOLAR_SCENE_ID];
  return builder(options);
}
