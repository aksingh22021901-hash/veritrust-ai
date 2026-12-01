"""Application settings loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    APP_NAME: str = "VeriTrust AI"
    APP_VERSION: str = "1.0.0"
    APP_ENV: str = "development"
    DEBUG: bool = True
    API_V1_PREFIX: str = "/api/v1"

    CORS_ORIGINS: str = (
        "http://localhost:5173,http://127.0.0.1:5173,"
        "http://localhost:3000,http://127.0.0.1:3000"
    )

    # Database: PostgreSQL in production, SQLite fallback in local development
    DATABASE_URL: str = "sqlite:///./veritrust.db"

    # Async Worker Queue (Celery + Redis). Optional in local mode.
    REDIS_URL: str = ""
    CELERY_BROKER_URL: str = ""
    CELERY_RESULT_BACKEND: str = ""

    # Hugging Face PyTorch Models
    ENABLE_HF_MODELS: bool = False
    HF_IMAGE_DETECTOR_MODEL: str = "Ateeqq/ai-vs-human-image-detector"
    HF_IMAGE_SECONDARY_MODEL: str = "Organika/sdxl-detector"
    HF_IMAGE_LEGACY_MODEL: str = "umm-maybe/AI-image-detector"
    HF_DEEPFAKE_FACE_MODEL: str = "dima806/deepfake_vs_real_image_detection"
    HF_HOME: str = "./.hf_cache"

    # Optional external LLM for Voice Assistant Q&A
    OPENAI_API_KEY: str = ""
    GEMINI_API_KEY: str = ""

    # Security & Privacy Limits
    MAX_IMAGE_SIZE_MB: int = 20
    MAX_VIDEO_SIZE_MB: int = 120
    TEMP_UPLOAD_TTL_SECONDS: int = 600
    AUTO_DELETE_MEDIA: bool = True
    LIVENESS_SESSION_TTL_SECONDS: int = 60

    TEMP_ROOT: Path = Path("./.veritrust_tmp")
    SAVED_ARTIFACTS_ROOT: Path = Path("./.veritrust_saved")

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def celery_enabled(self) -> bool:
        return bool(self.CELERY_BROKER_URL and self.REDIS_URL)


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.TEMP_ROOT.mkdir(parents=True, exist_ok=True)
    settings.SAVED_ARTIFACTS_ROOT.mkdir(parents=True, exist_ok=True)
    return settings
