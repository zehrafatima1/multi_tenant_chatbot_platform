"""
config/settings.py
==================
Single settings object for the entire application.
All values are read from environment variables with safe defaults.
"""

from functools import lru_cache
from typing import Optional

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ------------------------------------------------------------------
    # Application
    # ------------------------------------------------------------------
    APP_NAME: str = "MUNTQ-CaaS"
    APP_ENV: str = "development"       # development | staging | production
    DEBUG: bool = False
    SECRET_KEY: str = "change-me-in-production-use-a-long-random-string"
    ALLOWED_ORIGINS: str = "*"         # comma-separated CORS origins

    # ------------------------------------------------------------------
    # Database  (PostgreSQL + pgvector)
    # ------------------------------------------------------------------
    DATABASE_URL: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/chatbot_platform"

    # ------------------------------------------------------------------
    # Redis  (conversation memory)
    # ------------------------------------------------------------------
    REDIS_URL: str = "redis://localhost:6379/0"
    REDIS_TTL: int = 86400             # 24 h in seconds
    REDIS_WINDOW_SIZE: int = 20        # max messages kept per session

    # ------------------------------------------------------------------
    # LLM  (OpenAI-compatible endpoint)
    # ------------------------------------------------------------------
    LLM_API_KEY: str = "lm-studio"
    LLM_BASE_URL: str = "http://127.0.0.1:1234/v1"
    LLM_MODEL: str = "qwen/qwen3-vl-4b"
    LLM_TEMPERATURE: float = 0.2
    LLM_MAX_TOKENS: int = 2048
    LLM_MAX_ITERATIONS: int = 5        # agent tool-call loop limit

    # ------------------------------------------------------------------
    # Embeddings
    # ------------------------------------------------------------------
    EMBEDDING_API_KEY: str = "lm-studio"
    EMBEDDING_BASE_URL: str = "http://host.docker.internal:1234/v1"
    EMBEDDING_MODEL: str = "nomic-ai/nomic-embed-text-v1.5"
    EMBEDDING_DIM: int = 1024          # must match Vector(n) in schema.py
    EMBEDDING_BATCH_SIZE: int = 32

    # ------------------------------------------------------------------
    # Ingestion
    # ------------------------------------------------------------------
    CHUNK_SIZE: int = 600              # tokens per chunk (approx)
    CHUNK_OVERLAP: int = 100           # token overlap between chunks

    # ------------------------------------------------------------------
    # Email  (SMTP for booking / lead notifications)
    # ------------------------------------------------------------------
    SMTP_HOST: Optional[str] = None
    SMTP_PORT: int = 587
    SMTP_USER: Optional[str] = None
    SMTP_PASSWORD: Optional[str] = None
    SMTP_FROM: str = "noreply@muntq.com"

    # ------------------------------------------------------------------
    # Auth / JWT
    # ------------------------------------------------------------------
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24    # 24 h
    REFRESH_TOKEN_EXPIRE_DAYS: int = 30

    # ------------------------------------------------------------------
    # Validators
    # ------------------------------------------------------------------
    @field_validator("APP_ENV")
    @classmethod
    def validate_env(cls, v: str) -> str:
        allowed = {"development", "staging", "production"}
        if v not in allowed:
            raise ValueError(f"APP_ENV must be one of {allowed}")
        return v

    @property
    def allowed_origins_list(self) -> list[str]:
        return [o.strip() for o in self.ALLOWED_ORIGINS.split(",")]

    @property
    def is_production(self) -> bool:
        return self.APP_ENV == "production"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return a cached singleton Settings instance."""
    return Settings()
