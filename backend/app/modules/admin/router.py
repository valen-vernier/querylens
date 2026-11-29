"""Rutas HTTP de métricas administrativas."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

from app.db.dependencies import UowDep
from app.db.models import User
from app.modules.admin.schemas import AdminMetrics
from app.modules.admin.service import AdminMetricsService
from app.modules.auth.dependencies import RoleChecker

router = APIRouter(prefix="/api/v1/admin", tags=["admin"])
admin_only = RoleChecker(("admin",))


def get_admin_metrics_service(uow: UowDep) -> AdminMetricsService:
    """Construye el servicio de métricas del request."""
    return AdminMetricsService(uow)


AdminMetricsServiceDep = Annotated[AdminMetricsService, Depends(get_admin_metrics_service)]


@router.get("/metrics", response_model=AdminMetrics)
async def metrics(
    _admin: Annotated[User, Depends(admin_only)],
    service: AdminMetricsServiceDep,
) -> AdminMetrics:
    """Devuelve métricas agregadas; solo disponible para administradores."""
    return await service.get_metrics()
