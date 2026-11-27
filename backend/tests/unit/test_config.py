"""Pruebas unitarias de configuración."""

from __future__ import annotations

import pytest
from app.core.config import DEFAULT_DATABASE_URL, INSECURE_SECRET, Settings


def test_defaults_are_safe_for_local_development() -> None:
    """El proveedor mock permite trabajar sin claves externas."""
    settings = Settings(_env_file=None)

    assert settings.llm_provider == "mock"
    assert settings.database_url == DEFAULT_DATABASE_URL
    assert settings.app_schema == "app"
    assert settings.demo_schema == "demo"
    assert settings.statement_timeout_seconds == 5


def test_production_requires_strong_secret() -> None:
    """Producción rechaza el secreto de ejemplo."""
    with pytest.raises(ValueError, match="JWT_SECRET_KEY"):
        Settings(_env_file=None, environment="prod", jwt_secret_key=INSECURE_SECRET)


def test_production_accepts_strong_secret() -> None:
    """Producción arranca con un secreto suficientemente largo."""
    settings = Settings(
        _env_file=None,
        environment="prod",
        jwt_secret_key="a" * 40,
        llm_provider="anthropic",
        anthropic_api_key="test-key",
    )

    assert settings.jwt_secret_key.get_secret_value() == "a" * 40


def test_production_requires_api_key_for_anthropic() -> None:
    """El proveedor Anthropic exige clave en producción."""
    with pytest.raises(ValueError, match="ANTHROPIC_API_KEY"):
        Settings(
            _env_file=None, environment="prod", jwt_secret_key="a" * 40, llm_provider="anthropic"
        )


def test_sync_database_url_normalizes_asyncpg() -> None:
    """La URL síncrona elimina el sufijo asyncpg."""
    settings = Settings(_env_file=None, database_url="postgresql+asyncpg://u:p@localhost/db")

    assert settings.sync_database_url == "postgresql+psycopg://u:p@localhost/db"
