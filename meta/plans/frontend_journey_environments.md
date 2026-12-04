---
SECTION_ID: plans.frontend_journey_environments
TYPE: note
---

# Full 3D journey environments

NOTES: docs.frontend.journey_environments_req

- [x] Add shared environment contracts, procedural scene factories and resource cleanup.
- [x] Extend the existing globe renderer with sequential camera transitions and lifecycle controls.
- [x] Connect every registered category to its real 3D destination without changing analysis UI.
- [x] Add focused factory, transition and registry tests.
- [x] Run frontend tests/build, visually inspect key scenes, and update Spec Map results.

## Log

- Started from the existing Three.js globe, journey reducer and category registry; no new 3D dependency.
- Fixed initial WebGL state construction: environment factories no longer receive a mutable DOM object. The scene engine was validated with `npm --prefix frontend run build`, 34 passing Node tests, and desktop/mobile browser inspection.
- Browser run: no application JavaScript exceptions and no second Three.js renderer. Chromium/SwiftShader logged a Three.js logarithmic-depth shader compilation diagnostic during Earth setup; the scenes still rendered. Hardware-GPU validation remains necessary.
