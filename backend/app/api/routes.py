"""API routes for the TruthLens backend (Step 10: Step 9 pipeline behind /api/analyze)."""

import logging

from fastapi import APIRouter, Depends, HTTPException

from app.api.analysis_view import build_analysis_response
from app.config import settings
from app.schemas.analysis_schema import AnalysisRequest, AnalysisResponse
from app.services.analysis_pipeline import AnalysisPipeline, build_default_pipeline

router = APIRouter(prefix="/api")
logger = logging.getLogger(__name__)

# Generic message only: never expose exception text, provider bodies, keys or stack traces.
ANALYSIS_FAILED_DETAIL = 'Analysis failed due to an internal error. Please try again later.'


def get_pipeline() -> AnalysisPipeline:
    """Build the pipeline from current settings. Tests override this dependency."""
    return build_default_pipeline(settings)


@router.get("/health")
def health() -> dict:
    """Simple liveness check confirming the backend is running."""
    return {
        "status": "ok",
        "service": settings.app_name,
        "version": settings.app_version,
    }


@router.post("/analyze", response_model=AnalysisResponse)
def analyze(request: AnalysisRequest, pipeline: AnalysisPipeline = Depends(get_pipeline)) -> AnalysisResponse:
    """Run the Step 9 pipeline and return structured, evidence-grounded analysis.

    Stage failures and missing Tavily/GLM keys are reported inside the response
    (status, stages, warnings), not as HTTP errors. Only unexpected internal
    failures return HTTP 500 with a generic message.
    """
    try:
        result = pipeline.run(request.text, language=request.language)
        return build_analysis_response(result)
    except Exception:
        logger.exception("analysis request failed")  # server-side log only
        raise HTTPException(status_code=500, detail=ANALYSIS_FAILED_DETAIL) from None
