"""Casos de uso del catálogo de esquema."""

from __future__ import annotations

import asyncio
import re
from typing import NoReturn

from fastapi import status

from app.core.config import Settings
from app.core.errors import AppError, ErrorCode
from app.db.uow import UnitOfWork
from app.modules.schema_catalog.repository import SchemaCatalogRepository
from app.modules.schema_catalog.schemas import (
    ColumnInfo,
    IndexInfo,
    KeyInfo,
    TableDetail,
    TableInfo,
)

TABLE_NAME_PATTERN = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


class SchemaCatalogService:
    """Expone metadatos del esquema `demo` a los usuarios autorizados."""

    def __init__(self, uow: UnitOfWork, settings: Settings) -> None:
        self.settings = settings
        self.repository = SchemaCatalogRepository(uow.session, settings)

    async def list_tables(self) -> list[TableInfo]:
        """Devuelve las relaciones disponibles en el esquema consultable."""
        return await self.repository.list_tables()

    async def describe_table(self, name: str) -> TableDetail:
        """Devuelve columnas, claves e índices de una relación."""
        table = await self._get_table(name)
        columns, keys, indexes = await asyncio.gather(
            self.repository.list_columns(table.name),
            self.repository.list_keys(table.name),
            self.repository.list_indexes(table.name),
        )
        return TableDetail(
            name=table.name,
            kind=table.kind,
            columns=columns,
            keys=keys,
            indexes=indexes,
        )

    async def list_columns(self, name: str) -> list[ColumnInfo]:
        """Devuelve las columnas de una relación verificando su existencia."""
        return await self.repository.list_columns((await self._get_table(name)).name)

    async def list_keys(self, name: str) -> list[KeyInfo]:
        """Devuelve las claves de una relación verificando su existencia."""
        return await self.repository.list_keys((await self._get_table(name)).name)

    async def list_indexes(self, name: str) -> list[IndexInfo]:
        """Devuelve los índices de una relación verificando su existencia."""
        return await self.repository.list_indexes((await self._get_table(name)).name)

    async def _get_table(self, name: str) -> TableInfo:
        """Valida el identificador y que la relación exista en `demo`."""
        if not TABLE_NAME_PATTERN.fullmatch(name):
            self._not_found(name)
        tables = await self.repository.list_tables()
        for table in tables:
            if table.name == name:
                return table
        self._not_found(name)

    def _not_found(self, name: str) -> NoReturn:
        """Lanza el error de relación inexistente."""
        raise AppError(
            ErrorCode.NOT_FOUND,
            "La tabla no existe en el esquema consultable",
            status_code=status.HTTP_404_NOT_FOUND,
            details={"table": name, "schema": self.settings.demo_schema},
        )
