/**
 * Category -> visual scene registry (Phase 3). Visual routing only: a scene never
 * changes evidence, scores or any truth assessment.
 */

export const FALLBACK_SCENE = 'neutral_research';

/** Labels for the backend taxonomy (English UI copy only). */
export const CATEGORY_LABELS = {
  literature: 'Literature',
  history: 'History',
  marine_biology: 'Marine biology',
  biology: 'Biology',
  aerospace: 'Aerospace',
  astronomy: 'Astronomy',
  gastronomy: 'Gastronomy',
  science: 'Science',
  technology: 'Technology',
  medicine: 'Medicine',
  geography: 'Geography',
  economics: 'Economics',
  sports: 'Sports',
  art: 'Art',
  other: 'General research',
};

export const CATEGORY_SCENES = {
  literature: 'library',
  history: 'historical_expedition',
  marine_biology: 'ocean',
  biology: 'laboratory',
  aerospace: 'space',
  astronomy: 'observatory',
  gastronomy: 'kitchen',
  science: 'laboratory',
  technology: 'digital_lab',
  medicine: 'medical_lab',
  geography: 'globe_exploration',
  economics: 'financial_world',
  sports: 'stadium',
  art: 'art_studio',
  other: 'neutral_research',
};

/**
 * Every destination uses the same Three.js renderer. `detail: 'procedural'` marks
 * a complete lightweight destination, not a CSS placeholder or a truth assessment.
 */
export const SCENES = {
  globe_exploration: { label: 'Earth exploration', mode: 'globe', engine: 'shared-three', implemented: true, detail: 'full' },
  neutral_research: { label: 'Solar system', mode: '3d', engine: 'shared-three', implemented: true, detail: 'full' },
  ocean: { label: 'Ocean', mode: '3d', engine: 'shared-three', implemented: true, detail: 'full' },
  library: { label: 'Library', mode: '3d', engine: 'shared-three', implemented: true, detail: 'full' },
  historical_expedition: { label: 'Historical expedition', mode: '3d', engine: 'shared-three', implemented: true, detail: 'procedural' },
  laboratory: { label: 'Laboratory', mode: '3d', engine: 'shared-three', implemented: true, detail: 'procedural' },
  space: { label: 'Orbital expedition', mode: '3d', engine: 'shared-three', implemented: true, detail: 'procedural' },
  observatory: { label: 'Observatory', mode: '3d', engine: 'shared-three', implemented: true, detail: 'procedural' },
  kitchen: { label: 'Kitchen', mode: '3d', engine: 'shared-three', implemented: true, detail: 'procedural' },
  digital_lab: { label: 'Digital network', mode: '3d', engine: 'shared-three', implemented: true, detail: 'procedural' },
  medical_lab: { label: 'Medical laboratory', mode: '3d', engine: 'shared-three', implemented: true, detail: 'procedural' },
  financial_world: { label: 'Financial network', mode: '3d', engine: 'shared-three', implemented: true, detail: 'procedural' },
  stadium: { label: 'Stadium', mode: '3d', engine: 'shared-three', implemented: true, detail: 'procedural' },
  art_studio: { label: 'Art studio', mode: '3d', engine: 'shared-three', implemented: true, detail: 'procedural' },
};

const has = (object, key) => typeof key === 'string' && Object.prototype.hasOwnProperty.call(object, key);

/** Unknown or missing categories fall back to neutral_research, never to an invented scene. */
export function sceneForCategory(category) {
  const sceneId = has(CATEGORY_SCENES, category) ? CATEGORY_SCENES[category] : FALLBACK_SCENE;
  return resolveScene(sceneId);
}

/** Resolve a scene id; unknown ids fall back to neutral_research. */
export function resolveScene(sceneId) {
  const id = has(SCENES, sceneId) ? sceneId : FALLBACK_SCENE;
  return { id, ...SCENES[id] };
}

export function categoryLabel(category) {
  return has(CATEGORY_LABELS, category) ? CATEGORY_LABELS[category] : CATEGORY_LABELS.other;
}
