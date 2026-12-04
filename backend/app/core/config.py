"""Application configuration settings managed via Pydantic Settings."""

from functools import lru_cache
from typing import List, Optional, Union

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Centralized application settings loaded from environment variables and .env file."""

    # Application details
    app_name: str = "Trust-Aware Multi-Agent Orchestrator"
    app_version: str = "0.1.0"
    app_env: str = "development"
    debug: bool = True

    # API Routing
    api_v1_prefix: str = "/api/v1"

    # Server configuration
    host: str = "127.0.0.1"
    port: int = 8000

    # Logging
    log_level: str = "INFO"

    # Database connection URL (PostgreSQL default)
    database_url: str = "postgresql+psycopg://postgres:postgres@localhost:5432/trust_orchestrator"

    # Database connection pool and timeout settings (Day 30 Operational Hardening)
    db_pool_size: int = 10
    db_max_overflow: int = 20
    db_pool_timeout: float = 30.0
    db_pool_recycle: int = 1800
    db_connect_timeout: int = 5

    @field_validator("database_url", mode="after")
    @classmethod
    def validate_database_url(cls, v: str) -> str:
        """Ensure the database URL matches the installed PostgreSQL driver."""
        if v.startswith("postgresql+psycopg2://"):
            try:
                import psycopg2  # noqa: F401
            except ImportError:
                # Fall back to modern psycopg 3 driver if psycopg2 is unavailable
                return v.replace("postgresql+psycopg2://", "postgresql+psycopg://")
        elif v.startswith("postgresql://"):
            try:
                import psycopg2  # noqa: F401
            except ImportError:
                return v.replace("postgresql://", "postgresql+psycopg://")
        elif v.startswith("sqlite:///") and not v.startswith("sqlite:///:memory:"):
            from pathlib import Path

            rel_name = v.replace("sqlite:///./", "").replace("sqlite:///", "")
            backend_candidate = Path(__file__).resolve().parent.parent.parent / rel_name
            if backend_candidate.exists():
                return f"sqlite:///{backend_candidate.as_posix()}"
        return v

    # CORS configuration
    cors_origins: Union[List[str], str] = ["*"]

    # Real Agent / LLM Provider Configuration
    agent_execution_mode: str = "mock"  # "mock" or "live"
    llm_provider: str = "groq"
    llm_api_key: Optional[str] = None
    llm_api_base: Optional[str] = None
    llm_model: str = "qwen/qwen3.8-27b"
    llm_timeout_seconds: float = 60.0
    llm_max_retries: int = 2
    llm_temperature: float = 0.2
    real_agent_enabled: bool = False

    # Groq-Specific Configuration
    groq_api_key: Optional[str] = None
    groq_model: str = "qwen/qwen3.8-27b"
    groq_api_base: str = "https://api.groq.com"

    # Machine Learning Predictive Intelligence Configuration
    ml_enabled: bool = True
    ml_model_dir: str = "models"
    ml_min_training_samples: int = 10
    ml_random_seed: int = 42

    # Distributed Telemetry Transport Configuration (Day 27)
    telemetry_transport: str = "memory"
    redis_url: str = "redis://localhost:6379/0"
    redis_telemetry_channel: str = "telemetry:stream:events"
    redis_connection_timeout: float = 3.0
    redis_reconnect_attempts: int = 3
    telemetry_degraded_fallback: bool = True

    @field_validator("cors_origins", mode="before")
    @classmethod
    def assemble_cors_origins(cls, v: Union[str, List[str]]) -> List[str]:
        """Parse comma-separated strings into a list of origins."""
        if isinstance(v, str) and not v.startswith("["):
            return [i.strip() for i in v.split(",") if i.strip()]
        elif isinstance(v, list):
            return v
        return ["*"]

    model_config = SettingsConfigDict(
        env_file=(".env", "backend/.env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )


@lru_cache()
def get_settings() -> Settings:
    """Return a cached instance of the application settings."""
    return Settings()


settings = get_settings()


def mask_api_key(key: Optional[str] = None) -> str:
    """Mask an API key for safe display and logging without revealing secrets."""
    if not key or not key.strip():
        return "[NOT CONFIGURED]"
    key_str = key.strip()
    if len(key_str) <= 8:
        return key_str[:2] + "****"
    return f"{key_str[:3]}...{key_str[-4:]}"
