"""API routes for the TruthLens backend (Step 1: foundation only)."""

from fastapi import APIRouter

from app.config import settings
from app.schemas.analysis_schema import AnalysisRequest, AnalysisResponse

router = APIRouter(prefix="/api")


@router.get("/health")
def health() -> dict:
    """Simple liveness check confirming the backend is running."""
    return {
        "status": "ok",
        "service": settings.app_name,
        "version": settings.app_version,
    }


@router.post("/analyze", response_model=AnalysisResponse)
def analyze(request: AnalysisRequest) -> AnalysisResponse:
    """Validate the submitted text and return a clearly marked placeholder.

    NOTE: no fact-checking, ML or NLP is implemented yet (Step 1 scope).
    """
    return AnalysisResponse(
        status="placeholder",
        message=(
            "Fact-checking is not implemented yet - this is a placeholder response. "
            "Input was validated successfully."
        ),
        text_length=len(request.text),
    )
