"""Compatibilidad del ejecutor ubicado ahora en `app.modules.execution`."""

from __future__ import annotations

from app.modules.execution.executor import QueryExecutor
from app.modules.execution.schemas import ExecutionResult, QueryResult

__all__ = ["ExecutionResult", "QueryExecutor", "QueryResult"]
