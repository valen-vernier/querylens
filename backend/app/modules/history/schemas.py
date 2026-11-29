"""Contratos del historial y las consultas guardadas."""

from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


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
    question: str | None = Field(default=None, max_length=1000)
    tags: list[str] = Field(default_factory=list, max_length=10)
    visibility: Literal["private", "shared"] = "private"

    @field_validator("tags")
    @classmethod
    def normalize_tags(cls, value: list[str]) -> list[str]:
        """Normaliza etiquetas y rechaza valores vacíos o demasiado largos."""
        cleaned = [tag.strip() for tag in value]
        if any(not tag or len(tag) > 30 for tag in cleaned):
            raise ValueError("Las etiquetas deben tener entre 1 y 30 caracteres")
        return cleaned


class SavedQueryCreate(SavedQueryBase):
    """Solicitud de creación de una consulta guardada."""


class SavedQueryUpdate(BaseModel):
    """Solicitud de actualización parcial de una consulta guardada."""

    name: str | None = Field(default=None, min_length=1, max_length=120)
    sql: str | None = Field(default=None, min_length=1, max_length=5000)
    description: str | None = Field(default=None, max_length=500)
    question: str | None = Field(default=None, max_length=1000)
    tags: list[str] | None = Field(default=None, max_length=10)
    visibility: Literal["private", "shared"] | None = None

    @field_validator("tags")
    @classmethod
    def normalize_tags(cls, value: list[str] | None) -> list[str] | None:
        """Normaliza etiquetas opcionales con las mismas reglas que la creación."""
        if value is None:
            return None
        return SavedQueryBase.normalize_tags(value)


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
