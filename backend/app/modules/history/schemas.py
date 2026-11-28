"""Contratos del historial y las consultas guardadas."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class HistoryRead(BaseModel):
    """Registro de una consulta ejecutada por el usuario."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    question: str
    generated_sql: str | None
    status: str
    duration_ms: int | None
    error_message: str | None
    created_at: datetime
    finished_at: datetime | None


class HistoryList(BaseModel):
    """Lista paginada de historial."""

    items: list[HistoryRead]
    total: int


class SavedQueryBase(BaseModel):
    """Datos editables de una consulta guardada."""

    name: str = Field(min_length=1, max_length=120)
    sql: str = Field(min_length=1, max_length=5000)
    description: str | None = Field(default=None, max_length=500)


class SavedQueryCreate(SavedQueryBase):
    """Solicitud de creación de una consulta guardada."""


class SavedQueryUpdate(BaseModel):
    """Solicitud de actualización parcial de una consulta guardada."""

    name: str | None = Field(default=None, min_length=1, max_length=120)
    sql: str | None = Field(default=None, min_length=1, max_length=5000)
    description: str | None = Field(default=None, max_length=500)


class SavedQueryExecuteRequest(BaseModel):
    """Opciones de ejecución de una consulta guardada."""

    limit: int | None = Field(default=None, ge=1, le=1000)
    explain: bool = False


class SavedQueryRead(SavedQueryBase):
    """Consulta guardada devuelta por la API."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    created_at: datetime
    updated_at: datetime


class SavedQueryList(BaseModel):
    """Lista paginada de consultas guardadas."""

    items: list[SavedQueryRead]
    total: int
