"""Ejecución en modo solo lectura y sugerencia de visualización."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from datetime import date, datetime, time
from decimal import Decimal
from time import perf_counter
from typing import Literal
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.db.session import SessionFactory
from app.modules.execution.schemas import ChartSuggestion, ExecutionResult

IDENTIFIER_PATTERN = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
ColumnKind = Literal["temporal", "numeric", "categorical"]


class QueryExecutor:
    """Ejecuta SELECT validados con defensa en profundidad."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession] | None = None) -> None:
        self.session_factory = session_factory or SessionFactory

    async def execute(self, sql: str, settings: Settings, explain: bool = False) -> ExecutionResult:
        """Aplica límites de sesión, ejecuta la consulta y devuelve el resultado."""
        async with self.session_factory() as session:
            started = perf_counter()
            try:
                await self._configure_session(session, settings)
                result = await session.execute(text(sql))
                column_names = tuple(result.keys())
                columns = tuple(str(key) for key in column_names)
                raw_rows = tuple(dict(row) for row in result.mappings().all())
                rows = tuple(
                    {str(key): _to_json_value(value) for key, value in row.items()}
                    for row in raw_rows
                )
                plan = await self._explain(session, sql) if explain else None
                return ExecutionResult(
                    columns=list(columns),
                    rows=[dict(row) for row in rows],
                    row_count=len(rows),
                    duration_ms=_duration_ms(started),
                    chart=suggest_chart(columns, raw_rows),
                    explain=plan,
                )
            finally:
                await session.rollback()

    async def _explain(self, session: AsyncSession, sql: str) -> list[str]:
        """Obtiene el plan `EXPLAIN (ANALYZE, BUFFERS)` de la consulta."""
        result = await session.execute(text(f"EXPLAIN (ANALYZE, BUFFERS) {sql}"))
        return [str(row[0]) for row in result.all()]

    async def _configure_session(self, session: AsyncSession, settings: Settings) -> None:
        """Fija rol, esquema, timeout y transacción de solo lectura."""
        role = settings.analyst_role
        if not IDENTIFIER_PATTERN.fullmatch(role):
            raise ValueError("El rol de solo lectura no es un identificador válido")
        await session.execute(text(f"SET LOCAL ROLE {role}"))
        parameters = {
            "search_path": f"{settings.demo_schema},pg_catalog",
            "statement_timeout": str(settings.statement_timeout_seconds * 1000),
        }
        await session.execute(
            text("SELECT set_config('search_path', :search_path, true)"), parameters
        )
        await session.execute(
            text("SELECT set_config('statement_timeout', :statement_timeout, true)"),
            parameters,
        )
        await session.execute(text("SELECT set_config('transaction_read_only', 'on', true)"))


def suggest_chart(columns: Sequence[str], rows: Sequence[Mapping[str, object]]) -> ChartSuggestion:
    """Infiere un gráfico a partir de los tipos de la primera fila."""
    if not columns or not rows:
        return ChartSuggestion(kind="table")
    kinds = {column: _column_kind(rows[0].get(column)) for column in columns}
    temporal = [name for name, kind in kinds.items() if kind == "temporal"]
    numeric = [name for name, kind in kinds.items() if kind == "numeric"]
    categorical = [name for name, kind in kinds.items() if kind == "categorical"]

    if len(columns) == 1 and numeric:
        return ChartSuggestion(kind="metric", y=numeric[0])
    if temporal and numeric:
        return ChartSuggestion(kind="line", x=temporal[0], y=numeric[0])
    if categorical and numeric:
        return ChartSuggestion(kind="bar", x=categorical[0], y=numeric[0])
    if len(numeric) >= 2:
        return ChartSuggestion(kind="bar", x=numeric[0], y=numeric[1])
    if categorical:
        return ChartSuggestion(kind="pie", x=categorical[0])
    return ChartSuggestion(kind="table")


def _column_kind(value: object) -> ColumnKind:
    """Clasifica un valor de la primera fila para la heurística de gráfico."""
    if isinstance(value, datetime | date | time):
        return "temporal"
    if isinstance(value, int | float | Decimal) and not isinstance(value, bool):
        return "numeric"
    return "categorical"


def _to_json_value(value: object) -> object:
    """Convierte valores de PostgreSQL a tipos serializables en JSON."""
    if value is None or isinstance(value, str | int | float | bool):
        return value
    if isinstance(value, datetime | date | time):
        return value.isoformat()
    if isinstance(value, UUID):
        return str(value)
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, bytes | bytearray):
        return bytes(value).hex()
    if isinstance(value, list):
        return [_to_json_value(item) for item in value]
    if isinstance(value, dict):
        return {str(key): _to_json_value(item) for key, item in value.items()}
    return str(value)


def _duration_ms(started: float) -> int:
    """Devuelve los milisegundos transcurridos desde el inicio."""
    return max(0, int((perf_counter() - started) * 1000))
