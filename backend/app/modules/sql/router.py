"""Rutas HTTP de ejecución manual de SQL."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

from app.core.config import Settings, get_settings
from app.db.models import User
from app.modules.auth.dependencies import RoleChecker
from app.modules.sql.schemas import SqlExecuteRequest, SqlExecuteResponse
from app.modules.sql.service import SqlService

router = APIRouter(prefix="/sql", tags=["sql"])

analyst_only = RoleChecker(("analyst", "admin"))
SettingsDep = Annotated[Settings, Depends(get_settings)]


def get_sql_service(settings: SettingsDep) -> SqlService:
    """Construye el servicio de SQL manual del request."""
    return SqlService(settings)


SqlServiceDep = Annotated[SqlService, Depends(get_sql_service)]


@router.post("/execute", response_model=SqlExecuteResponse)
async def execute_sql(
    request: SqlExecuteRequest,
    _user: Annotated[User, Depends(analyst_only)],
    service: SqlServiceDep,
) -> SqlExecuteResponse:
    """Ejecuta una SELECT validada sobre `demo` en modo solo lectura."""
    return await service.execute(request)
