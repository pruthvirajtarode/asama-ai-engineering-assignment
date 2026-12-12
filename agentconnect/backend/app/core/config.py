"""Application configuration powered by pydantic-settings."""

import os
import tempfile
from functools import lru_cache
from pathlib import Path
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict

_BACKEND_DIR = Path(__file__).resolve().parent.parent.parent
if os.environ.get("VERCEL") == "1":
    _DEFAULT_SQLITE_URL = f"sqlite:///{(Path(tempfile.gettempdir()) / 'agentconnect.db').as_posix()}"
else:
    _DEFAULT_SQLITE_URL = f"sqlite:///{(_BACKEND_DIR / 'agentconnect.db').as_posix()}"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "AgentConnect"
    APP_ENV: str = "development"
    DEBUG: bool = True
    API_V1_PREFIX: str = "/api/v1"
    SECRET_KEY: str = "dev-secret-key-replace-in-production"

    # Database (defaults to agentconnect/backend/agentconnect.db regardless of CWD)
    DATABASE_URL: str = _DEFAULT_SQLITE_URL

    # Redis & Celery
    REDIS_URL: str = "redis://localhost:6379/0"
    CELERY_BROKER_URL: str = "redis://localhost:6379/0"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/1"
    USE_CELERY: bool = False

    # Embeddings & Reranker
    EMBEDDING_PROVIDER: str = "deterministic"  # deterministic | sentence_transformers | openai
    EMBEDDING_MODEL: str = "sentence-transformers/all-MiniLM-L6-v2"
    EMBEDDING_DIM: int = 384

    RERANKER_PROVIDER: str = "calibrated"  # calibrated | cross_encoder | openai
    RERANKER_MODEL: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"

    # Routing Defaults
    ROUTING_TOP_K: int = 50
    ROUTING_THRESHOLD: float = 0.75
    ROUTING_MAX_NOTIFICATIONS: int = 5

    # Feedback Learning Safeguards
    FEEDBACK_MIN_OBSERVATIONS: int = 3
    FEEDBACK_MAX_ADJUSTMENT: float = 0.15
    FEEDBACK_EMA_ALPHA: float = 0.25

    # Webhook Delivery
    WEBHOOK_TIMEOUT_SECONDS: float = 5.0
    WEBHOOK_MAX_RETRIES: int = 3
    WEBHOOK_BACKOFF_BASE_SECONDS: int = 2
    WEBHOOK_CIRCUIT_BREAKER_THRESHOLD: int = 5
    WEBHOOK_CIRCUIT_BREAKER_RESET_SECONDS: int = 60

    # Optional OpenAI
    OPENAI_API_KEY: str = ""
    OPENAI_MODEL: str = "gpt-4o-mini"

    # CORS
    CORS_ORIGINS: str = "http://localhost:5173,http://localhost:3000"

    @property
    def cors_origins_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def normalized_database_url(self) -> str:
        url = self.DATABASE_URL.strip()
        if url.startswith("postgres://"):
            return "postgresql+psycopg2://" + url[len("postgres://") :]
        if url.startswith("postgresql://") and "+psycopg2" not in url:
            return "postgresql+psycopg2://" + url[len("postgresql://") :]
        return url

    @property
    def is_postgres(self) -> bool:
        return self.normalized_database_url.startswith("postgresql")


@lru_cache
def get_settings() -> Settings:
    return Settings()
