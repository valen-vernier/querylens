"""Caso de uso de ejecución manual con el mismo guardián de SQL."""

from __future__ import annotations

from app.core.config import Settings
from app.modules.execution.executor import QueryExecutor
from app.modules.sql.schemas import SqlExecuteRequest, SqlExecuteResponse
from app.modules.sql_guard.validator import validate_sql


class SqlService:
    """Valida y ejecuta SQL introducida manualmente."""

    def __init__(self, settings: Settings, executor: QueryExecutor | None = None) -> None:
        self.settings = settings
        self.executor = executor or QueryExecutor()

    async def execute(self, request: SqlExecuteRequest) -> SqlExecuteResponse:
        """Aplica el guard, ejecuta la consulta y devuelve el resultado."""
        validated = validate_sql(request.sql, self.settings, request.limit)
        result = await self.executor.execute(validated.sql, self.settings, request.explain)
        return SqlExecuteResponse(sql=validated.sql, **result.model_dump())
