"""Rutas HTTP del flujo de consulta en lenguaje natural."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

from app.core.config import Settings, get_settings
from app.core.llm import get_llm_provider
from app.db.dependencies import UowDep
from app.db.models import User
from app.modules.ask.schemas import AskRequest, AskResponse
from app.modules.ask.service import AskService
from app.modules.auth.dependencies import RoleChecker

router = APIRouter(prefix="/ask", tags=["ask"])

allowed_roles = RoleChecker(("viewer", "analyst", "admin"))

SettingsDep = Annotated[Settings, Depends(get_settings)]


def get_ask_service(uow: UowDep, settings: SettingsDep) -> AskService:
    """Construye el servicio de consulta del request."""
    return AskService(uow, settings, get_llm_provider(settings))


AskServiceDep = Annotated[AskService, Depends(get_ask_service)]


@router.post("", response_model=AskResponse)
async def ask(
    request: AskRequest,
    user: Annotated[User, Depends(allowed_roles)],
    service: AskServiceDep,
) -> AskResponse:
    """Genera, valida y ejecuta una consulta para el usuario autenticado."""
    return await service.ask(user.id, request)
