"""Pruebas del orquestador de consultas y la limitación de frecuencia."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest
from app.core.config import Settings
from app.core.errors import AppError, ErrorCode
from app.db.models import AuditLog, QueryHistory
from app.modules.ask.executor import QueryResult
from app.modules.ask.rate_limit import InMemoryRateLimiter
from app.modules.ask.schemas import AskRequest
from app.modules.ask.service import AskService
from app.modules.execution.schemas import ChartSuggestion


class FakeLLM:
    """Proveedor que devuelve una SQL fija."""

    def __init__(self, sql: str) -> None:
        self.sql = sql

    async def generate_sql(self, question: str, schema_hint: str) -> str:
        """Devuelve la SQL configurada."""
        del question, schema_hint
        return self.sql


class FakeExecutor:
    """Ejecutor que devuelve un resultado fijo."""

    async def execute(self, sql: str, settings: Settings) -> QueryResult:
        """Devuelve una fila determinista."""
        del sql, settings
        return QueryResult(
            columns=("answer",),
            rows=({"answer": 1},),
            row_count=1,
            duration_ms=1,
            chart=ChartSuggestion(kind="metric", y="answer"),
        )


class FakeLimiter:
    """Limitador que nunca rechaza solicitudes."""

    async def check(self, user_id: object, limit: int, now: float | None = None) -> None:
        """No aplica límites en la prueba."""
        del user_id, limit, now


def build_service(sql: str = "SELECT 1 AS answer") -> tuple[AskService, MagicMock, AsyncMock]:
    """Construye el servicio con dependencias simuladas."""
    settings = Settings(_env_file=None)
    session = MagicMock()
    commit = AsyncMock()
    flush = AsyncMock()
    uow = SimpleNamespace(session=session, commit=commit, flush=flush)
    service = AskService(
        uow=uow,
        settings=settings,
        llm=FakeLLM(sql),
        executor=FakeExecutor(),
        limiter=FakeLimiter(),
    )
    return service, session, commit


async def test_ask_returns_validated_result() -> None:
    """El flujo correcto devuelve filas, columnas y SQL con límite."""
    service, session, commit = build_service()

    response = await service.ask(uuid4(), AskRequest(question="dame un número"))

    assert response.generated_sql == "SELECT 1 AS answer LIMIT 100"
    assert response.columns == ["answer"]
    assert response.rows == [{"answer": 1}]
    assert response.row_count == 1
    commit.assert_awaited_once()
    added = [call.args[0] for call in session.add.call_args_list]
    assert any(isinstance(entity, QueryHistory) for entity in added)
    assert any(isinstance(entity, AuditLog) for entity in added)


async def test_ask_publishes_progress_states() -> None:
    """El flujo notifica los estados del pipeline al canal de progreso."""
    service, _, _ = build_service()
    states: list[str] = []

    async def progress(state: str) -> None:
        states.append(state)

    await service.ask(uuid4(), AskRequest(question="dame un número"), progress)

    assert states == ["generating_sql", "validating", "executing", "done"]


async def test_ask_records_invalid_sql_error() -> None:
    """Una SQL rechazada se registra como error y se vuelve a lanzar."""
    service, session, commit = build_service("DELETE FROM demo.orders")

    with pytest.raises(AppError) as exc_info:
        await service.ask(uuid4(), AskRequest(question="borra todo"))

    assert exc_info.value.code == ErrorCode.INVALID_SQL
    commit.assert_awaited_once()
    history = next(
        call.args[0]
        for call in session.add.call_args_list
        if isinstance(call.args[0], QueryHistory)
    )
    assert history.status == "error"
    assert history.error_message == "La consulta generada no es segura"


async def test_rate_limiter_rejects_excess_requests() -> None:
    """La ventana deslizante limita las consultas por usuario."""
    limiter = InMemoryRateLimiter()
    user_id = uuid4()

    await limiter.check(user_id, 2, now=0)
    await limiter.check(user_id, 2, now=1)

    with pytest.raises(AppError) as exc_info:
        await limiter.check(user_id, 2, now=2)

    assert exc_info.value.code == ErrorCode.RATE_LIMITED
    await limiter.check(user_id, 2, now=60)
