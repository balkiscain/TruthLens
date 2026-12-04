---
SECTION_ID: docs.frontend.journey_environments_req
TYPE: note
---

# Full 3D journey environments

KIND: spec
IMPL: frontend/src/components/globeScene.js, frontend/src/scenes/SceneRenderer.jsx, frontend/src/scenes/environments, frontend/src/scenes/transitionPlanner.js
TESTS: frontend/src/scenes/environments.test.js, frontend/src/scenes/transitionPlanner.test.js, frontend/src/scenes/sceneRegistry.test.js, frontend/src/journey/journeyEngine.test.js
TEST_RUN: 2026-12-04T05:39:34Z — `npm --prefix frontend test`: 33/33 passed; `npm --prefix frontend run build`: passed, 55 modules, 706.44 kB JS (193.79 kB gzip); live Chromium: one canvas across Earth/ocean/library/observatory/solar-system transitions, no console errors.

The investigation journey uses real procedural Three.js scenes while preserving the existing agent, claims and evidence interface.

## Requirements

- R1. THE frontend SHALL use one shared Three.js renderer, camera and control lifecycle for the globe and all category destinations.
- R2. WHEN a journey stop changes THE camera SHALL travel through the globe gateway with an atmospheric transition before entering the destination.
- R3. THE system SHALL provide distinct procedural 3D scenes for every registered category, with the solar system as the unknown/other fallback.
- R4. WHEN journey playback is paused, resumed or manually navigated THE active destination and current results SHALL remain synchronized and immediately accessible.
- R5. THE runtime SHALL bound pixel ratio and particles, suspend work offscreen or in hidden tabs, respect reduced motion, and dispose replaced scene resources.
- R6. IF WebGL is unavailable THEN THE interface SHALL retain a readable static fallback and all agent controls.
- R7. THE scenes SHALL remain visual routing only and SHALL NOT alter claims, evidence, scores or explanations.

## Test cases

- TC1 (R1, R3): Construct every environment factory; expect unique scene content, valid camera settings and safe disposal.
- TC2 (R2): Plan globe-to-themed, themed-to-themed and reduced-motion transitions; expect the globe gateway and bounded duration.
- TC3 (R3): Resolve every backend category and unknown values; expect registered destinations and the solar-system fallback.
- TC4 (R4): Revisit, skip, pause and resume stops; expect the existing journey reducer and results selection to remain correct.
- TC5 (R5, R6) [live]: Inspect the running application; expect one canvas, readable controls, no new console errors and a responsive layout.
- TC6 (R7): Run journey and scene unit tests; expect claim IDs and result-only fields to remain unchanged.

## Implemented architecture

- `frontend/src/components/globeScene.js` owns the only `WebGLRenderer`, `PerspectiveCamera`, `OrbitControls`, Earth, starfield and animation loop. `createEnvironmentScene()` enables destination lifecycle management without duplicating the globe.
- `frontend/src/scenes/SceneRenderer.jsx` is the persistent React mount and keyboard/button control surface.
- `frontend/src/scenes/environments/` contains shared lifecycle/geometry helpers and procedural factories. Each factory returns a detached `Group`, camera/target, update function and idempotent disposal.
- `frontend/src/scenes/transitionPlanner.js` defines depart → Earth gateway → arrive. Camera interpolation is eased; scene changes occur behind an atmospheric veil. Reduced motion uses immediate transitions.
- `other`/unknown scenes resolve to a real eight-planet solar system. Its UI explicitly states that sizes and distances are illustrative, not to scale.
- Initial and final-results scenes return to Earth. Existing claim grouping, playback, skip/revisit and result behavior remain unchanged.

## Scene coverage

| Destination | Implementation |
| --- | --- |
| Earth | Original textured interactive globe |
| Solar system | Eight orbiting/rotating planets, Sun, Saturn rings, asteroid instances, stars and particle nebula |
| Ocean | Reef, 16 animated fish, bubbles, surface, depth fog and light shafts |
| Library | Architectural shelves, instanced books, dust, warm lighting and a turning page |
| History / aerospace / astronomy / kitchen / science / biology / medicine / technology / economics / sports / art | Distinct procedural 3D geometry, lights, materials, fog/depth and animation |

No new model, image, video or audio assets were introduced.

## Results

- TC1 — PASS: one canvas and renderer across route changes.
- TC2 — PASS: Node transition tests verify an Earth gateway for different-scene travel.
- TC3 — PASS: all environment factories construct, animate and dispose in offline tests; all taxonomy mappings have a factory.
- TC4 — PASS: animation checks cover planetary orbits, fish movement and the library page turn.
- TC5 — PASS: desktop browser inspected Earth → ocean → library → solar system and the UI controls; mobile Earth/input layout remained usable. A real backend analysis produced Literature → History → Final results; timeline revisit opened the 3D history scene, with one canvas and the original claim preserved. The final live revisit emitted no matching JavaScript/WebGL console errors.
- TC6 — DIAGNOSTIC: Chromium/SwiftShader emitted a Three.js logarithmic-depth shader compilation message during Earth setup. Scenes rendered and no application JavaScript exception appeared; hardware-GPU verification is still required.
- `npm --prefix frontend test`: 34/34 passing.
- `npm --prefix frontend run build`: passing. JS 803.86 kB (205.72 kB gzip); CSS 24.34 kB (5.12 kB gzip).

Known limits: the non-headline destinations are stylized procedural scenes rather than photorealistic reconstructions. All factories are eagerly bundled. Continuous rendering is used only for active animated 3D scenes; hidden/offscreen rendering and reduced-motion behavior are retained from the shared globe loop.
