"""Request/response schemas for the /api/analyze endpoint."""

from pydantic import BaseModel, Field, field_validator

from app.config import settings


class AnalysisRequest(BaseModel):
    text: str = Field(
        ...,
        description="Claim text to analyze",
        examples=["Scientists have discovered a new technology."],
    )

    @field_validator("text")
    @classmethod
    def validate_text(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Text must not be empty or whitespace-only.")
        if len(value) > settings.max_text_length:
            raise ValueError(
                f"Text exceeds the maximum allowed length of {settings.max_text_length} characters."
            )
        return value


class AnalysisResponse(BaseModel):
    status: str
    message: str
    text_length: int
