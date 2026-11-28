"""Ejecución de SQL validada contra el esquema de solo lectura."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time
from decimal import Decimal
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.db.session import SessionFactory


@dataclass(frozen=True)
class QueryResult:
    """Columnas y filas devueltas por una consulta."""

    columns: tuple[str, ...]
    rows: tuple[dict[str, object], ...]


class QueryExecutor:
    """Ejecuta SELECT validados en una transacción temporal de solo lectura."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession] | None = None) -> None:
        self.session_factory = session_factory or SessionFactory

    async def execute(self, sql: str, settings: Settings) -> QueryResult:
        """Aplica límites de sesión y devuelve filas serializables."""
        async with self.session_factory() as session:
            try:
                await self._configure_session(session, settings)
                result = await session.execute(text(sql))
                keys = result.keys()
                columns = tuple(str(key) for key in keys)
                rows = tuple(
                    {str(key): _to_json_value(value) for key, value in row.items()}
                    for row in result.mappings().all()
                )
                return QueryResult(columns=columns, rows=rows)
            finally:
                await session.rollback()

    async def _configure_session(self, session: AsyncSession, settings: Settings) -> None:
        """Configura esquema, timeout y modo de solo lectura."""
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
