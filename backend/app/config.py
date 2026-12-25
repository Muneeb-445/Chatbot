"""Application configuration loaded from environment variables and .env."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Project root is two levels up from backend/app/config.py
PROJECT_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    """Centralized settings for the AI Personal Assistant."""

    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # LLM settings
    LLM_MODE: Literal["mock", "groq"] = "mock"
    GROQ_API_KEY: str = ""
    GROQ_MODEL: str = "llama-3.3-70b-versatile"

    # Auth & security
    SECRET_KEY: str = "dev-secret-key-change-me"
    ACCESS_TOKEN_MINUTES: int = 60

    # Storage
    DATABASE_URL: str = f"sqlite:///{(BACKEND_DIR / 'data' / 'chatbot.db').as_posix()}"
    CHROMA_PATH: str = str(BACKEND_DIR / "data" / "chroma")
    UPLOAD_DIR: str = str(BACKEND_DIR / "data" / "uploads")

    # Limits & CORS
    MAX_UPLOAD_MB: int = 20
    CHAT_RATE_LIMIT_PER_MIN: int = 30
    MAX_MESSAGE_CHARS: int = 8000
    CORS_ORIGINS: str = "http://localhost:8000,http://127.0.0.1:8000"
    LOG_LEVEL: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    LOG_FORMAT: Literal["json", "text"] = "json"

    @field_validator("DATABASE_URL", mode="after")
    @classmethod
    def normalize_database_url(cls, value: str) -> str:
        """Resolve relative SQLite paths from the project root."""
        if not value.startswith("sqlite"):
            return value
        if value == "sqlite:///:memory:":
            return value

        prefix = "sqlite:///"
        if not value.startswith(prefix):
            return value

        db_path = value[len(prefix):].replace("\\", "/")
        if db_path.lower().startswith(("c:/", "d:/", "e:/", "f:/", "g:/", "h:/")):
            return f"{prefix}{db_path}"

        path = Path(db_path)
        if not path.is_absolute():
            path = PROJECT_ROOT / path
        resolved = path.resolve()
        return f"{prefix}{resolved.as_posix()}"

    @field_validator("CHROMA_PATH", "UPLOAD_DIR", mode="after")
    @classmethod
    def normalize_storage_path(cls, value: str) -> str:
        """Resolve relative ChromaDB and upload paths from the project root."""
        path = Path(value)
        if not path.is_absolute():
            path = PROJECT_ROOT / path
        return str(path.resolve())

    @field_validator("LLM_MODE", mode="before")
    @classmethod
    def normalize_llm_mode(cls, value: str) -> str:
        """Normalize LLM_MODE to lowercase."""
        return value.strip().lower() if isinstance(value, str) else value

    @property
    def cors_origin_list(self) -> list[str]:
        """Parse comma-separated CORS origins."""
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    """Return cached Settings instance."""
    return Settings()
