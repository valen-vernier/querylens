"""Rutas HTTP de autenticación."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.core.config import Settings, get_settings
from app.db.dependencies import UowDep
from app.modules.auth.dependencies import UserDep
from app.modules.auth.schemas import (
    LoginRequest,
    RefreshRequest,
    RegisterRequest,
    TokenResponse,
    UserRead,
    user_to_read,
)
from app.modules.auth.service import AuthService

router = APIRouter(prefix="/auth", tags=["auth"])

SettingsDep = Annotated[Settings, Depends(get_settings)]


def get_auth_service(uow: UowDep, settings: SettingsDep) -> AuthService:
    """Construye el servicio de autenticación del request."""
    return AuthService(uow, settings)


AuthServiceDep = Annotated[AuthService, Depends(get_auth_service)]


@router.post(
    "/register",
    response_model=UserRead,
    status_code=status.HTTP_201_CREATED,
)
async def register(request: RegisterRequest, service: AuthServiceDep) -> UserRead:
    """Registra un usuario nuevo con rol viewer."""
    return await service.register(request)


@router.post("/login", response_model=TokenResponse)
async def login(request: LoginRequest, service: AuthServiceDep) -> TokenResponse:
    """Autentica credenciales y devuelve tokens JWT."""
    return await service.login(request)


@router.post("/refresh", response_model=TokenResponse)
async def refresh(request: RefreshRequest, service: AuthServiceDep) -> TokenResponse:
    """Renueva el par de tokens a partir de un token de refresco válido."""
    return await service.refresh(request)


@router.get("/me", response_model=UserRead)
async def me(user: UserDep) -> UserRead:
    """Devuelve el perfil del usuario autenticado."""
    return user_to_read(user)
