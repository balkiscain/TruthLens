"""Application configuration, loaded from environment variables (.env supported)."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "TruthLens API"
    app_version: str = "0.1.0"
    debug: bool = False

    # Maximum accepted text length for /api/analyze (characters)
    max_text_length: int = 10_000

    # Comma-separated list of allowed CORS origins (React frontend)
    cors_origins: str = "http://localhost:3000,http://localhost:5173"

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


settings = Settings()
