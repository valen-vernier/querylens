"""Pruebas del validador de SQL."""

from __future__ import annotations

import pytest
from app.core.config import Settings
from app.core.errors import AppError, ErrorCode
from app.modules.ask.validator import validate_sql

settings = Settings(_env_file=None)


def test_valid_select_gets_default_limit() -> None:
    """Una SELECT simple recibe el límite por defecto."""
    result = validate_sql("SELECT * FROM demo.orders", settings)

    assert result.limit == settings.default_query_limit
    assert "LIMIT 100" in result.sql
    assert result.tables == ("demo.orders",)


def test_requested_limit_is_applied() -> None:
    """El límite solicitado se aplica sin superar el de la consulta."""
    result = validate_sql("SELECT * FROM demo.orders LIMIT 50", settings, requested_limit=10)

    assert result.limit == 10
    assert "LIMIT 10" in result.sql


@pytest.mark.parametrize(
    "sql",
    [
        "DELETE FROM demo.orders",
        "SELECT 1; DELETE FROM demo.orders",
        "SELECT * FROM app.users",
        "SELECT pg_sleep(1)",
        "SELECT * FROM demo.orders FOR UPDATE",
        "SELECT * INTO demo.copy FROM demo.orders",
        "SELECT * FROM demo.orders LIMIT 2000",
        "SELECT * FROM demo.orders LIMIT unknown",
    ],
)
def test_unsafe_or_invalid_sql_is_rejected(sql: str) -> None:
    """Sentencias peligrosas o fuera de demo se rechazan."""
    with pytest.raises(AppError) as exc_info:
        validate_sql(sql, settings)

    assert exc_info.value.code == ErrorCode.INVALID_SQL


def test_requested_limit_above_maximum_is_rejected() -> None:
    """El límite de la solicitud no puede superar el máximo."""
    with pytest.raises(AppError) as exc_info:
        validate_sql("SELECT 1", settings, requested_limit=5000)

    assert exc_info.value.code == ErrorCode.INVALID_SQL
