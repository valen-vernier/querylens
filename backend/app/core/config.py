"""Configuración centralizada de QueryLens mediante variables de entorno."""

from __future__ import annotations

from functools import lru_cache
from typing import Literal, Self

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_DATABASE_URL = "postgresql+psycopg://querylens:querylens@localhost:5432/querylens"
INSECURE_SECRET = "change-me-in-env"


class Settings(BaseSettings):
    """Valores de configuración compartidos por todos los módulos."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    environment: Literal["dev", "test", "prod"] = "dev"
    database_url: str = DEFAULT_DATABASE_URL
    app_schema: str = "app"
    demo_schema: str = "demo"
    analyst_role: str = "analyst_ro"

    jwt_secret_key: SecretStr = SecretStr(INSECURE_SECRET)
    jwt_algorithm: str = "HS256"
    access_token_ttl_seconds: int = Field(default=900, gt=0)
    refresh_token_ttl_seconds: int = Field(default=604800, gt=0)

    llm_provider: Literal["mock", "anthropic"] = "mock"
    anthropic_api_key: SecretStr | None = None
    anthropic_model: str = "claude-sonnet-5-5"

    default_query_limit: int = Field(default=100, gt=0, le=1000)
    max_query_limit: int = Field(default=1000, gt=0)
    statement_timeout_seconds: int = Field(default=5, gt=0)
    ask_rate_limit_per_minute: int = Field(default=10, gt=0)
    widget_timeout_seconds: float = Field(default=5.0, gt=0, le=60)
    dashboard_cache_ttl_seconds: int = Field(default=60, gt=0, le=3600)

    cors_origins: list[str] = Field(
        default_factory=lambda: ["http://localhost:5173", "http://127.0.0.1:5173"]
    )
    seed_orders: int = Field(default=100_000, gt=0)
    seed_random_seed: int = 20260101
    seed_demo_password: SecretStr = SecretStr("QueryLens123!")

    @model_validator(mode="after")
    def validate_production_settings(self) -> Self:
        """Exige secretos seguros y proveedor completo cuando el entorno es producción."""
        if self.environment == "prod":
            secret = self.jwt_secret_key.get_secret_value()
            if secret == INSECURE_SECRET or len(secret) < 32:
                raise ValueError("JWT_SECRET_KEY debe tener al menos 32 caracteres en producción")
            if self.llm_provider == "anthropic" and self.anthropic_api_key is None:
                raise ValueError("ANTHROPIC_API_KEY es obligatoria con LLM_PROVIDER=anthropic")
        return self

    @property
    def sync_database_url(self) -> str:
        """Devuelve la URL con el driver psycopg síncrono para herramientas de CLI."""
        return self.database_url.replace("+asyncpg", "+psycopg")


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Devuelve la configuración cacheada del proceso."""
    return Settings()
