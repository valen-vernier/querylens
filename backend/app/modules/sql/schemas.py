"""Contratos de ejecución manual de SQL."""

from __future__ import annotations

from pydantic import BaseModel, Field

from app.modules.execution.schemas import ExecutionResult


class SqlExecuteRequest(BaseModel):
    """Consulta SQL enviada directamente por el usuario."""

    sql: str = Field(min_length=1, max_length=5000)
    limit: int | None = Field(default=None, ge=1, le=1000)
    explain: bool = False


class SqlExecuteResponse(ExecutionResult):
    """Resultado de la consulta junto con la SQL final validada."""

    sql: str
