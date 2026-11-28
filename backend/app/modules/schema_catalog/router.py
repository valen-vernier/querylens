"""Rutas HTTP del catálogo de esquema consultable."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

from app.core.config import Settings, get_settings
from app.db.dependencies import UowDep
from app.db.models import User
from app.modules.auth.dependencies import RoleChecker
from app.modules.schema_catalog.schemas import (
    ColumnInfo,
    IndexInfo,
    KeyInfo,
    TableDetail,
    TableInfo,
)
from app.modules.schema_catalog.service import SchemaCatalogService

router = APIRouter(prefix="/schema", tags=["schema"])

any_user = RoleChecker(("viewer", "analyst", "admin"))
SettingsDep = Annotated[Settings, Depends(get_settings)]


def get_schema_service(uow: UowDep, settings: SettingsDep) -> SchemaCatalogService:
    """Construye el servicio del catálogo para el request."""
    return SchemaCatalogService(uow, settings)


SchemaServiceDep = Annotated[SchemaCatalogService, Depends(get_schema_service)]


@router.get("/tables", response_model=list[TableInfo])
async def list_tables(
    _user: Annotated[User, Depends(any_user)],
    service: SchemaServiceDep,
) -> list[TableInfo]:
    """Lista tablas, vistas y vistas materializadas de `demo`."""
    return await service.list_tables()


@router.get("/tables/{table}", response_model=TableDetail)
async def describe_table(
    table: str,
    _user: Annotated[User, Depends(any_user)],
    service: SchemaServiceDep,
) -> TableDetail:
    """Devuelve el detalle completo de una relación."""
    return await service.describe_table(table)


@router.get("/tables/{table}/columns", response_model=list[ColumnInfo])
async def list_columns(
    table: str,
    _user: Annotated[User, Depends(any_user)],
    service: SchemaServiceDep,
) -> list[ColumnInfo]:
    """Devuelve las columnas de una relación."""
    return await service.list_columns(table)


@router.get("/tables/{table}/keys", response_model=list[KeyInfo])
async def list_keys(
    table: str,
    _user: Annotated[User, Depends(any_user)],
    service: SchemaServiceDep,
) -> list[KeyInfo]:
    """Devuelve las claves de una relación."""
    return await service.list_keys(table)


@router.get("/tables/{table}/indexes", response_model=list[IndexInfo])
async def list_indexes(
    table: str,
    _user: Annotated[User, Depends(any_user)],
    service: SchemaServiceDep,
) -> list[IndexInfo]:
    """Devuelve los índices de una relación."""
    return await service.list_indexes(table)
