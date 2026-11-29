"""Rutas HTTP de dashboards y widgets."""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status

from app.core.config import Settings, get_settings
from app.db.dependencies import UowDep
from app.db.models import User
from app.modules.auth.dependencies import RoleChecker
from app.modules.dashboards.schemas import (
    DashboardCreate,
    DashboardDataResponse,
    DashboardDetail,
    DashboardRead,
    DashboardUpdate,
    WidgetBatchRequest,
    WidgetCreate,
    WidgetDataRequest,
    WidgetRead,
    WidgetUpdate,
)
from app.modules.dashboards.service import DashboardsService
from app.modules.sql.schemas import SqlExecuteResponse

router = APIRouter(prefix="/dashboards", tags=["dashboards"])
read_roles = RoleChecker(("viewer", "analyst", "admin"))
write_roles = RoleChecker(("analyst", "admin"))
SettingsDep = Annotated[Settings, Depends(get_settings)]


def get_dashboards_service(uow: UowDep, settings: SettingsDep) -> DashboardsService:
    """Construye el servicio de dashboards del request."""
    return DashboardsService(uow, settings)


DashboardsServiceDep = Annotated[DashboardsService, Depends(get_dashboards_service)]


@router.get("", response_model=list[DashboardRead])
async def list_dashboards(
    user: Annotated[User, Depends(read_roles)],
    service: DashboardsServiceDep,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[DashboardRead]:
    """Lista los dashboards del usuario autenticado."""
    return await service.list_dashboards(user.id, limit, offset)


@router.post("", response_model=DashboardRead, status_code=status.HTTP_201_CREATED)
async def create_dashboard(
    request: DashboardCreate,
    user: Annotated[User, Depends(write_roles)],
    service: DashboardsServiceDep,
) -> DashboardRead:
    """Crea un dashboard para el usuario autenticado."""
    return await service.create_dashboard(user.id, request)


@router.get("/{dashboard_id}", response_model=DashboardDetail)
async def get_dashboard(
    dashboard_id: UUID,
    user: Annotated[User, Depends(read_roles)],
    service: DashboardsServiceDep,
) -> DashboardDetail:
    """Devuelve un dashboard con sus widgets."""
    return await service.get_dashboard(user.id, dashboard_id)


@router.patch("/{dashboard_id}", response_model=DashboardRead)
async def update_dashboard(
    dashboard_id: UUID,
    request: DashboardUpdate,
    user: Annotated[User, Depends(write_roles)],
    service: DashboardsServiceDep,
) -> DashboardRead:
    """Actualiza un dashboard."""
    return await service.update_dashboard(user.id, dashboard_id, request)


@router.delete("/{dashboard_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_dashboard(
    dashboard_id: UUID,
    user: Annotated[User, Depends(write_roles)],
    service: DashboardsServiceDep,
) -> None:
    """Elimina un dashboard."""
    await service.delete_dashboard(user.id, dashboard_id)


@router.get("/{dashboard_id}/widgets", response_model=list[WidgetRead])
async def list_widgets(
    dashboard_id: UUID,
    user: Annotated[User, Depends(read_roles)],
    service: DashboardsServiceDep,
) -> list[WidgetRead]:
    """Lista los widgets de un dashboard."""
    return await service.list_widgets(user.id, dashboard_id)


@router.post(
    "/{dashboard_id}/widgets", response_model=WidgetRead, status_code=status.HTTP_201_CREATED
)
async def create_widget(
    dashboard_id: UUID,
    request: WidgetCreate,
    user: Annotated[User, Depends(write_roles)],
    service: DashboardsServiceDep,
) -> WidgetRead:
    """Añade un widget validado al dashboard."""
    return await service.create_widget(user.id, dashboard_id, request)


@router.patch("/{dashboard_id}/widgets/{widget_id}", response_model=WidgetRead)
async def update_widget(
    dashboard_id: UUID,
    widget_id: UUID,
    request: WidgetUpdate,
    user: Annotated[User, Depends(write_roles)],
    service: DashboardsServiceDep,
) -> WidgetRead:
    """Actualiza un widget del dashboard."""
    return await service.update_widget(user.id, dashboard_id, widget_id, request)


@router.delete("/{dashboard_id}/widgets/{widget_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_widget(
    dashboard_id: UUID,
    widget_id: UUID,
    user: Annotated[User, Depends(write_roles)],
    service: DashboardsServiceDep,
) -> None:
    """Elimina un widget del dashboard."""
    await service.delete_widget(user.id, dashboard_id, widget_id)


@router.post("/{dashboard_id}/data", response_model=DashboardDataResponse)
async def execute_dashboard(
    dashboard_id: UUID,
    request: WidgetBatchRequest,
    user: Annotated[User, Depends(read_roles)],
    service: DashboardsServiceDep,
) -> DashboardDataResponse:
    """Ejecuta todos los widgets del dashboard con timeout y errores aislados."""
    return await service.execute_dashboard(
        user.id,
        [role.name for role in user.roles],
        dashboard_id,
        request,
    )


@router.post("/{dashboard_id}/widgets/{widget_id}/data", response_model=SqlExecuteResponse)
async def execute_widget(
    dashboard_id: UUID,
    widget_id: UUID,
    request: WidgetDataRequest,
    user: Annotated[User, Depends(read_roles)],
    service: DashboardsServiceDep,
) -> SqlExecuteResponse:
    """Ejecuta la consulta asociada a un widget."""
    return await service.execute_widget(
        user.id,
        dashboard_id,
        widget_id,
        request.limit,
        request.explain,
        [role.name for role in user.roles],
    )
