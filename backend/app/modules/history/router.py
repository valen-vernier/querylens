"""Rutas HTTP del historial y las consultas guardadas."""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status

from app.core.config import Settings, get_settings
from app.db.dependencies import UowDep
from app.db.models import User
from app.modules.auth.dependencies import RoleChecker
from app.modules.history.schemas import (
    HistoryList,
    HistoryRead,
    SavedQueryCreate,
    SavedQueryExecuteRequest,
    SavedQueryList,
    SavedQueryRead,
    SavedQueryUpdate,
)
from app.modules.history.service import HistoryService
from app.modules.sql.schemas import SqlExecuteResponse

router = APIRouter(prefix="/history", tags=["history"])
saved_router = APIRouter(prefix="/queries", tags=["queries"])
allowed_roles = RoleChecker(("viewer", "analyst", "admin"))
SettingsDep = Annotated[Settings, Depends(get_settings)]


def get_history_service(uow: UowDep, settings: SettingsDep) -> HistoryService:
    """Construye el servicio de historial del request."""
    return HistoryService(uow, settings)


HistoryServiceDep = Annotated[HistoryService, Depends(get_history_service)]


@router.get("", response_model=HistoryList)
async def list_history(
    user: Annotated[User, Depends(allowed_roles)],
    service: HistoryServiceDep,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> HistoryList:
    """Lista el historial de consultas del usuario autenticado."""
    return await service.list_history(user.id, limit, offset)


@router.get("/{history_id}", response_model=HistoryRead)
async def get_history(
    history_id: UUID,
    user: Annotated[User, Depends(allowed_roles)],
    service: HistoryServiceDep,
) -> HistoryRead:
    """Devuelve un registro concreto del historial."""
    return await service.get_history(user.id, history_id)


@saved_router.get("", response_model=SavedQueryList)
async def list_saved_queries(
    user: Annotated[User, Depends(allowed_roles)],
    service: HistoryServiceDep,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> SavedQueryList:
    """Lista las consultas guardadas del usuario autenticado."""
    return await service.list_saved(user.id, limit, offset)


@saved_router.post("", response_model=SavedQueryRead, status_code=status.HTTP_201_CREATED)
async def create_saved_query(
    request: SavedQueryCreate,
    user: Annotated[User, Depends(allowed_roles)],
    service: HistoryServiceDep,
) -> SavedQueryRead:
    """Guarda una nueva consulta SQL validada."""
    return await service.create_saved(user.id, request)


@saved_router.get("/{saved_id}", response_model=SavedQueryRead)
async def get_saved_query(
    saved_id: UUID,
    user: Annotated[User, Depends(allowed_roles)],
    service: HistoryServiceDep,
) -> SavedQueryRead:
    """Devuelve una consulta guardada por identificador."""
    return await service.get_saved(user.id, saved_id)


@saved_router.patch("/{saved_id}", response_model=SavedQueryRead)
async def update_saved_query(
    saved_id: UUID,
    request: SavedQueryUpdate,
    user: Annotated[User, Depends(allowed_roles)],
    service: HistoryServiceDep,
) -> SavedQueryRead:
    """Actualiza los datos de una consulta guardada."""
    return await service.update_saved(user.id, saved_id, request)


@saved_router.delete("/{saved_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_saved_query(
    saved_id: UUID,
    user: Annotated[User, Depends(allowed_roles)],
    service: HistoryServiceDep,
) -> None:
    """Elimina una consulta guardada."""
    await service.delete_saved(user.id, saved_id)


@saved_router.post("/{saved_id}/execute", response_model=SqlExecuteResponse)
async def execute_saved_query(
    saved_id: UUID,
    request: SavedQueryExecuteRequest,
    user: Annotated[User, Depends(allowed_roles)],
    service: HistoryServiceDep,
) -> SqlExecuteResponse:
    """Ejecuta una consulta guardada con las mismas garantías que el SQL manual."""
    return await service.execute_saved(user.id, saved_id, request.limit, request.explain)
