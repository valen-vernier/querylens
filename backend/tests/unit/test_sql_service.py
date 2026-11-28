"""Pruebas del servicio de ejecución manual de SQL."""

from __future__ import annotations

import pytest
from app.core.config import Settings
from app.core.errors import AppError, ErrorCode
from app.modules.execution.schemas import ChartSuggestion, ExecutionResult
from app.modules.sql.schemas import SqlExecuteRequest
from app.modules.sql.service import SqlService

settings = Settings(_env_file=None)


class FakeExecutor:
    """Ejecutor que registra los argumentos recibidos."""

    def __init__(self) -> None:
        self.sql: str | None = None
        self.explain: bool | None = None

    async def execute(
        self, sql: str, _settings: Settings, explain: bool = False
    ) -> ExecutionResult:
        """Devuelve un resultado fijo y recuerda la consulta."""
        self.sql = sql
        self.explain = explain
        return ExecutionResult(
            columns=["answer"],
            rows=[{"answer": 1}],
            row_count=1,
            duration_ms=1,
            chart=ChartSuggestion(kind="metric", y="answer"),
        )


async def test_sql_service_validates_before_executing() -> None:
    """El servicio aplica el guardián y propaga la solicitud de EXPLAIN."""
    executor = FakeExecutor()
    service = SqlService(settings, executor)  # type: ignore[arg-type]

    response = await service.execute(
        SqlExecuteRequest(sql="SELECT * FROM demo.orders LIMIT 10", explain=True)
    )

    assert response.sql == "SELECT * FROM demo.orders LIMIT 10"
    assert executor.sql == response.sql
    assert executor.explain is True


async def test_sql_service_rejects_malicious_sql_before_executing() -> None:
    """Una consulta peligrosa nunca llega al ejecutor."""
    executor = FakeExecutor()
    service = SqlService(settings, executor)  # type: ignore[arg-type]

    with pytest.raises(AppError) as exc_info:
        await service.execute(SqlExecuteRequest(sql="DELETE FROM demo.orders"))

    assert exc_info.value.code == ErrorCode.INVALID_SQL
    assert executor.sql is None
