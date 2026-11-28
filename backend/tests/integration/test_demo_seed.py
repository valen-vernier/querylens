"""Integración real de la migración `demo`, el seed y el rol `analyst_ro`."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from app.core.config import get_settings
from sqlalchemy import create_engine as sync_create_engine
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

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


def test_demo_schema_contains_analytical_objects(
    postgres_url: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """La migración crea tablas, vistas, índices y el rol de solo lectura."""
    monkeypatch.setenv("DATABASE_URL", postgres_url)
    get_settings.cache_clear()
    command.upgrade(Config(str(ALEMBIC_INI)), "head")

    engine = sync_create_engine(postgres_url)
    try:
        with engine.connect() as connection:
            tables = set(
                connection.execute(
                    text("SELECT tablename FROM pg_tables WHERE schemaname='demo'")
                ).scalars()
            )
            assert {
                "customers",
                "categories",
                "products",
                "orders",
                "order_items",
                "payments",
                "shipments",
            } <= tables
            views = set(
                connection.execute(
                    text("SELECT matviewname FROM pg_matviews WHERE schemaname='demo'")
                ).scalars()
            )
            assert "mv_top_products" in views
            role = connection.execute(
                text("SELECT rolname FROM pg_roles WHERE rolname='analyst_ro'")
            ).scalar_one()
            assert role == "analyst_ro"
    finally:
        engine.dispose()
    get_settings.cache_clear()


async def test_seed_is_reproducible_and_ro_cannot_write(
    postgres_url: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """El seed es determinista y el rol analista no puede modificar datos."""
    from seeds.demo_seed import run_seed
    from sqlalchemy.ext.asyncio import create_async_engine

    monkeypatch.setenv("DATABASE_URL", postgres_url)
    get_settings.cache_clear()
    await run_seed(get_settings(), 50, True, 42)

    engine = create_async_engine(postgres_url)
    try:
        async with engine.connect() as connection:
            first = await connection.execute(
                text("SELECT md5(string_agg(t::text, '|' ORDER BY id)) FROM demo.orders t")
            )
            first_hash = first.scalar_one()
    finally:
        await engine.dispose()

    await run_seed(get_settings(), 50, True, 42)
    engine = create_async_engine(postgres_url)
    try:
        async with engine.connect() as connection:
            second = await connection.execute(
                text("SELECT md5(string_agg(t::text, '|' ORDER BY id)) FROM demo.orders t")
            )
            assert second.scalar_one() == first_hash
            await connection.execute(text("SET LOCAL ROLE analyst_ro"))
            count = await connection.execute(text("SELECT count(*) FROM demo.orders"))
            assert count.scalar_one() == 50
            with pytest.raises(DBAPIError):
                await connection.execute(
                    text(
                        "INSERT INTO demo.orders (customer_id, status, total_amount) "
                        "VALUES (1, 'paid', 1)"
                    )
                )
            await connection.rollback()
    finally:
        await engine.dispose()
    get_settings.cache_clear()
