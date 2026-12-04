export const TRANSITION_MS = 1600;
export const GLOBE_GATEWAY = 'globe_exploration';

/** Pure transition contract shared by the renderer and deterministic tests. */
export function createTransitionPlan(from, to, { reducedMotion = false } = {}) {
  if (from === to || reducedMotion) {
    return { from, to, duration: 0, phases: [{ id: 'arrive', sceneId: to, start: 0, end: 1 }] };
  }
  return {
    from,
    to,
    duration: TRANSITION_MS,
    phases: [
      { id: 'depart', sceneId: from, start: 0, end: 0.42 },
      { id: 'gateway', sceneId: GLOBE_GATEWAY, start: 0.42, end: 0.62 },
      { id: 'arrive', sceneId: to, start: 0.62, end: 1 },
    ],
  };
}

export function sampleTransition(plan, progress) {
  const clamped = Math.max(0, Math.min(1, progress));
  const phase = plan.phases.find((item) => clamped >= item.start && clamped < item.end)
    ?? plan.phases[plan.phases.length - 1];
  const localProgress = (clamped - phase.start) / Math.max(0.0001, phase.end - phase.start);
  return {
    phase,
    localProgress: Math.max(0, Math.min(1, localProgress)),
    eased: localProgress * localProgress * (3 - 2 * localProgress),
    veilOpacity: plan.duration === 0 ? 0 : Math.sin(clamped * Math.PI) * 0.88,
  };
}
