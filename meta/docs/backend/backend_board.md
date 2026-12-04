---
SECTION_ID: docs.backend.backend_board
TYPE: board
---

# TruthLens Backend

SUMMARY: FastAPI foundation: health check, analyze placeholder, env config & CORS
TEST_RUN: all — 181 tests, 1.90s, 181/181 green (Step 9 orchestration)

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
  context:
    title: Entity and context extraction
    text: "Adds source-backed names, dates, quantities and context to EN/FR/MSA claims."
    color: purple
    notes: [docs.backend.context_req]
    plans: [plans.backend_context]
  evidence:
    title: Evidence retrieval
    text: "Searches for sources with traceable metadata and relevance signals. No verdicts."
    color: orange
    notes: [docs.backend.evidence_req]
    plans: [plans.backend_evidence]
  assessment:
    title: Evidence analysis
    text: "Compares source passages to individual claims. Abstains when evidence is unclear."
    color: teal
    notes: [docs.backend.evidence_analysis_req]
    plans: [plans.backend_evidence_analysis]
  scoring:
    title: Explainable scoring
    text: "Aggregates independent source assessments into explainable evidence-strength categories, never truth probabilities."
    color: purple
    notes: [docs.backend.evidence_scoring_req]
    plans: [plans.backend_evidence_scoring]
  explanations:
    title: Intelligent explanations
    text: "Turns scores and evidence into claim-specific EN/FR/MSA explanations; LLM optional, templates always work offline."
    color: blue
    notes: [docs.backend.explanations_req]
    plans: [plans.backend_explanations]
  pipeline:
    title: End-to-end orchestration
    text: "Runs Steps 2–8 in one immutable result with per-stage timings, isolated failures, and safe fallbacks. Not exposed by /api/analyze yet."
    color: teal
    notes: [docs.backend.pipeline_req]
    plans: [plans.backend_pipeline]

EDGES: |
  - {from: config, to: analyze, label: limits}
  - {from: analyze, to: preprocess, label: pipeline}
  - {from: preprocess, to: claims, label: PreprocessingResult}
  - {from: claims, to: context, label: ExtractionResult}
  - {from: context, to: evidence, label: ContextResult}
  - {from: evidence, to: assessment, label: EvidenceResult}
  - {from: assessment, to: scoring, label: AnalysisResult}
  - {from: scoring, to: explanations, label: ScoringResult}
  - {from: explanations, to: pipeline, label: PipelineResult}

LAYOUT: |
  health: {x: 0, y: 0}
  analyze: {x: 280, y: 0}
  config: {x: 560, y: 0}
  preprocess: {x: 840, y: 0}
  claims: {x: 1120, y: 0}
  context: {x: 1400, y: 0}
  evidence: {x: 1680, y: 0}
  assessment: {x: 1960, y: 0}
  scoring: {x: 2240, y: 0}
  explanations: {x: 2520, y: 0}
  pipeline: {x: 2800, y: 0}
