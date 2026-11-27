"""Integración real de Alembic con PostgreSQL 16 vía testcontainers."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from app.core.config import get_settings
from sqlalchemy import create_engine, inspect

pytest.importorskip("testcontainers")
from testcontainers.community.postgres import PostgresContainer

pytestmark = pytest.mark.integration

ALEMBIC_INI = Path(__file__).resolve().parents[2] / "alembic.ini"


@pytest.fixture(scope="module")
def postgres_url() -> Iterator[str]:
    """Levanta PostgreSQL 16 o salta la prueba si Docker no está disponible."""
    try:
        with PostgresContainer(
            "postgres:16", username="querylens", password="querylens", dbname="querylens"
        ) as container:
            yield container.get_connection_url().replace("psycopg2", "psycopg")
    except Exception as exc:
        pytest.skip(f"Docker no disponible para tests de integración: {exc}")


def test_alembic_creates_and_drops_app_schema(
    postgres_url: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """La migración inicial es aplicable y reversible sobre Postgres real."""
    monkeypatch.setenv("DATABASE_URL", postgres_url)
    get_settings.cache_clear()
    alembic_config = Config(str(ALEMBIC_INI))

    command.upgrade(alembic_config, "head")

    engine = create_engine(postgres_url)
    try:
        inspector = inspect(engine)
        assert "app" in inspector.get_schema_names()
        assert {
            "users",
            "roles",
            "user_roles",
            "query_history",
            "saved_queries",
            "dashboards",
            "dashboard_widgets",
            "audit_log",
        } <= set(inspector.get_table_names(schema="app"))
    finally:
        engine.dispose()

    command.downgrade(alembic_config, "base")
    get_settings.cache_clear()
