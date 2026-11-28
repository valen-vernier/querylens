"""Pruebas del ejecutor seguro y de la heurística de gráficos."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any

import pytest
from app.core.config import Settings
from app.modules.execution.executor import QueryExecutor, suggest_chart
from app.modules.execution.schemas import ChartSuggestion

settings = Settings(_env_file=None)


class FakeResult:
    """Resultado mínimo de SQLAlchemy para las pruebas."""

    def __init__(self, columns: tuple[str, ...] = (), rows: tuple[object, ...] = ()) -> None:
        self.columns = columns
        self.rows = rows

    def keys(self) -> tuple[str, ...]:
        """Devuelve los nombres de columna."""
        return self.columns

    def mappings(self) -> FakeResult:
        """Devuelve el propio resultado para encadenar ``.all()``."""
        return self

    def all(self) -> tuple[object, ...]:
        """Devuelve las filas simuladas."""
        return self.rows


class FakeSession:
    """Sesión asíncrona simulada que registra las sentencias recibidas."""

    def __init__(self, results: list[FakeResult]) -> None:
        self.results = results
        self.statements: list[str] = []
        self.parameters: list[dict[str, object] | None] = []
        self.rollback_called = False

    async def execute(
        self, statement: object, parameters: dict[str, object] | None = None
    ) -> FakeResult:
        """Registra la sentencia y devuelve el siguiente resultado preparado."""
        self.statements.append(str(statement))
        self.parameters.append(parameters)
        return self.results.pop(0)

    async def rollback(self) -> None:
        """Marca la sesión como revertida."""
        self.rollback_called = True


class FakeSessionFactory:
    """Factoría de sesiones que siempre entrega la misma instancia."""

    def __init__(self, session: FakeSession) -> None:
        self.session = session

    def __call__(self) -> FakeSessionFactory:
        """Devuelve el contexto asíncrono de la sesión."""
        return self

    async def __aenter__(self) -> FakeSession:
        """Entrega la sesión simulada."""
        return self.session

    async def __aexit__(self, *_args: object) -> None:
        """Cierra el contexto sin efectos."""
        return None


def configured_results(
    query_result: FakeResult, plan: FakeResult | None = None
) -> list[FakeResult]:
    """Prepara los resultados de configuración, consulta y plan."""
    results = [FakeResult() for _ in range(4)]
    results.append(query_result)
    if plan is not None:
        results.append(plan)
    return results


async def test_executor_applies_read_only_settings_and_serializes_values() -> None:
    """El executor configura la sesión, convierte valores e infiere el gráfico."""
    query_result = FakeResult(
        ("day", "total"),
        ({"day": datetime(2026, 1, 2, 3, 4, 5), "total": Decimal("12.50")},),
    )
    session = FakeSession(configured_results(query_result))
    executor = QueryExecutor(session_factory=FakeSessionFactory(session))  # type: ignore[arg-type]

    result = await executor.execute("SELECT * FROM demo.v_sales_daily", settings)

    assert session.statements[0] == "SET LOCAL ROLE analyst_ro"
    assert "demo,pg_catalog" in str(session.parameters[1])
    assert "'statement_timeout': '5000'" in str(session.parameters[2])
    assert session.statements[-1] == "SELECT * FROM demo.v_sales_daily"
    assert result.rows == [{"day": "2026-01-02T03:04:05", "total": "12.50"}]
    assert result.row_count == 1
    assert result.chart.kind == "line"
    assert result.chart.x == "day"
    assert result.chart.y == "total"
    assert session.rollback_called is True


async def test_executor_returns_explain_plan_when_requested() -> None:
    """El plan EXPLAIN se añade al resultado cuando se solicita."""
    plan = FakeResult(rows=(("Seq Scan on orders",), ("Planning Time: 0.1 ms",)))
    session = FakeSession(configured_results(FakeResult(("answer",), ({"answer": 1},)), plan))
    executor = QueryExecutor(session_factory=FakeSessionFactory(session))  # type: ignore[arg-type]

    result = await executor.execute("SELECT 1 AS answer", settings, explain=True)

    assert result.explain == ["Seq Scan on orders", "Planning Time: 0.1 ms"]
    assert any("EXPLAIN (ANALYZE, BUFFERS)" in statement for statement in session.statements)


@pytest.mark.parametrize(
    ("columns", "row", "expected"),
    [
        ((), {}, ChartSuggestion(kind="table")),
        (("total",), {"total": 10}, ChartSuggestion(kind="metric", y="total")),
        (
            ("day", "total"),
            {"day": date(2026, 1, 1), "total": 10},
            ChartSuggestion(kind="line", x="day", y="total"),
        ),
        (
            ("status", "total"),
            {"status": "paid", "total": 10},
            ChartSuggestion(kind="bar", x="status", y="total"),
        ),
        (
            ("a", "b"),
            {"a": 1, "b": 2},
            ChartSuggestion(kind="bar", x="a", y="b"),
        ),
        (("status",), {"status": "paid"}, ChartSuggestion(kind="pie", x="status")),
    ],
)
def test_suggest_chart(
    columns: tuple[str, ...], row: dict[str, Any], expected: ChartSuggestion
) -> None:
    """La heurística selecciona el gráfico según el tipo de la primera fila."""
    assert suggest_chart(columns, (row,)) == expected
