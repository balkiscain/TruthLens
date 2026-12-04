---
SECTION_ID: docs.backend.backend_board
TYPE: board
---

# TruthLens Backend

SUMMARY: FastAPI foundation: health check, analyze placeholder, env config & CORS
TEST_RUN: all — 39 tests, 2.68s, 39/39 green (2026-12-04)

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
  preprocess:
    title: Preprocess (service)
    text: "Cleans submitted text (whitespace) and detects EN/FR language. No ML models."
    color: teal
    notes: [docs.backend.preprocessing_req]
  claims:
    title: Claim extraction (service)
    text: "Extracts EN/FR/MSA factual candidates and source spans. Not exposed by the API."
    color: green
    notes: [docs.backend.claims_req]

EDGES: |
  - {from: config, to: analyze, label: limits}
  - {from: analyze, to: preprocess, label: pipeline}
  - {from: preprocess, to: claims, label: PreprocessingResult}

LAYOUT: |
  health: {x: 0, y: 0}
  analyze: {x: 280, y: 0}
  config: {x: 560, y: 0}
  preprocess: {x: 840, y: 0}
  claims: {x: 1120, y: 0}
