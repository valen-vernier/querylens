"""Contratos del catálogo de esquema consultable."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

RelationKind = Literal["table", "view", "materialized_view"]
KeyKind = Literal["primary_key", "foreign_key", "unique"]


class TableInfo(BaseModel):
    """Relación disponible en el esquema `demo`."""

    name: str
    kind: RelationKind


class ColumnInfo(BaseModel):
    """Columna de una relación del esquema `demo`."""

    name: str
    data_type: str
    is_nullable: bool
    is_primary_key: bool
    is_foreign_key: bool
    default: str | None
    foreign_table: str | None


class KeyInfo(BaseModel):
    """Restricción de clave de una relación."""

    name: str
    kind: KeyKind
    columns: list[str]
    foreign_table: str | None


class IndexInfo(BaseModel):
    """Índice de una relación."""

    name: str
    columns: list[str]
    is_unique: bool


class TableDetail(BaseModel):
    """Descripción completa de una relación consultable."""

    name: str
    kind: RelationKind
    columns: list[ColumnInfo]
    keys: list[KeyInfo]
    indexes: list[IndexInfo]
