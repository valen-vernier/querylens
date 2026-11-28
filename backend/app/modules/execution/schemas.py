"""Contratos de resultados de ejecución y visualización."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

ChartKind = Literal["table", "bar", "line", "pie", "metric"]


class ChartSuggestion(BaseModel):
    """Sugerencia de gráfico derivada de los tipos de columnas."""

    kind: ChartKind
    x: str | None = None
    y: str | None = None


class ExecutionResult(BaseModel):
    """Resultado serializable de una consulta validada."""

    columns: list[str]
    rows: list[dict[str, object]]
    row_count: int
    duration_ms: int
    chart: ChartSuggestion
    explain: list[str] | None = None


QueryResult = ExecutionResult
