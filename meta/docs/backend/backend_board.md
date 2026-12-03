---
SECTION_ID: docs.backend.backend_board
TYPE: board
---

# TruthLens Backend

SUMMARY: FastAPI foundation: health check, analyze placeholder, env config & CORS

NODES: |
  health:
    title: Health
    text: "GET /api/health confirms the backend is running."
    color: green
    notes: [docs.backend.health_req]
  analyze:
    title: Analyze (placeholder)
    text: "POST /api/analyze validates the text and returns a clearly marked placeholder. No fact-checking yet."
    color: blue
    notes: [docs.backend.analyze_req]
  config:
    title: Config & CORS
    text: "Env-based settings: max text length, CORS origins for the React frontend."
    color: gray
    notes: [docs.backend.config_req]

EDGES: |
  - {from: config, to: analyze, label: limits}

LAYOUT: |
  health: {x: 0, y: 0}
  analyze: {x: 280, y: 0}
  config: {x: 560, y: 0}
