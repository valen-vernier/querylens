"""Contratos de entrada y salida del flujo de consulta."""

from __future__ import annotations

from uuid import UUID

from pydantic import BaseModel, Field


class AskRequest(BaseModel):
    """Pregunta en lenguaje natural enviada por el usuario."""

    question: str = Field(min_length=1, max_length=1000)
    limit: int | None = Field(default=None, ge=1, le=1000)


class AskResponse(BaseModel):
    """Resultado de una consulta ejecutada correctamente."""

    id: UUID
    question: str
    generated_sql: str
    limit: int
    columns: list[str]
    rows: list[dict[str, object]]
    row_count: int
    duration_ms: int
