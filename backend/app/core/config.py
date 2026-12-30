"""Application configuration loaded from environment variables and .env."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, ValidationInfo, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# This file lives at backend/app/core/config.py
PROJECT_ROOT = Path(__file__).resolve().parents[3]
BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Centralized settings for the AI Personal Assistant."""

    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        validate_default=True,
        hide_input_in_errors=True,  # DATABASE_URL contains a password
    )

    # LLM settings
    LLM_MODE: Literal["mock", "live"] = "mock"  # live: real models
    GROQ_API_KEY: str = ""
    GEMINI_API_KEY: str = ""
    # For users who have not chosen a model. All models are in ai/llm/models.py
    GROQ_MODEL: str = "openai/gpt-oss-20b"
    # Groq's limit for each of its models, only used in scripts.log_report
    GROQ_DAILY_TOKENS: int = Field(default=200_000, ge=1)

    # Auth & security
    SECRET_KEY: str = "dev-secret-key-change-me"
    ACCESS_TOKEN_MINUTES: int = 60

    # Storage
    DATABASE_URL: str = ""
    REDIS_URL: str = "redis://127.0.0.1:6379/0"
    UPLOAD_DIR: str = str(BACKEND_DIR / "data" / "uploads")

    # Limits & CORS
    MAX_UPLOAD_MB: int = 20
    # Processing a PDF never uses more CPU threads than this, so the computer stays usable
    MAX_CPU_THREADS: int = Field(default=2, ge=1)
    # OCR takes several seconds per page, so only this many scanned pages are read per PDF
    MAX_OCR_PAGES: int = Field(default=30, ge=0)
    # Better order for PDF search results, for about 1.5 seconds more per search
    RERANK_ENABLED: bool = True
    CHAT_RATE_LIMIT_PER_MIN: int = Field(default=30, ge=1)
    MAX_MESSAGE_CHARS: int = 8000
    CORS_ORIGINS: str = "http://localhost:8000,http://127.0.0.1:8000"
    LOG_LEVEL: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    LOG_FORMAT: Literal["table", "json", "text"] = "table"  # in the terminal
    LOG_FILE: str = str(BACKEND_DIR / "data" / "logs" / "app.log")  # JSON; empty for no file

    @field_validator("DATABASE_URL")
    @classmethod
    def require_postgres_url(cls, value: str) -> str:
        """Fail early with a helpful message when the database is not configured."""
        if not value.startswith("postgresql+psycopg://"):
            raise ValueError(
                "DATABASE_URL must be set in .env and start with postgresql+psycopg:// (see README.md)"
            )
        return value

    @field_validator("UPLOAD_DIR", "LOG_FILE", mode="after")
    @classmethod
    def normalize_storage_path(cls, value: str, info: ValidationInfo) -> str:
        """Resolve a relative path from the project root."""
        if info.field_name == "LOG_FILE" and not value.strip():
            return ""
        path = Path(value)
        if not path.is_absolute():
            path = PROJECT_ROOT / path
        return str(path.resolve())

    @field_validator("LLM_MODE", mode="before")
    @classmethod
    def normalize_llm_mode(cls, value: str) -> str:
        """Normalize LLM_MODE to lowercase. "groq" is the older name of "live"."""
        if not isinstance(value, str):
            return value
        value = value.strip().lower()
        return "live" if value == "groq" else value

    @property
    def cors_origin_list(self) -> list[str]:
        """Parse comma-separated CORS origins."""
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    """Return cached Settings instance."""
    return Settings()
