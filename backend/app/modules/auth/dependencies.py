"""Dependencias de autenticación y control de roles."""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import Depends, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.config import Settings, get_settings
from app.core.errors import AppError, ErrorCode
from app.db.dependencies import UowDep
from app.db.models import User
from app.modules.auth.repository import AuthRepository
from app.modules.auth.tokens import decode_token

security = HTTPBearer(auto_error=False)

CredentialsDep = Annotated[HTTPAuthorizationCredentials | None, Depends(security)]
SettingsDep = Annotated[Settings, Depends(get_settings)]


async def get_current_user(
    credentials: CredentialsDep,
    uow: UowDep,
    settings: SettingsDep,
) -> User:
    """Resuelve el usuario autenticado a partir del token Bearer."""
    if credentials is None:
        raise AppError(
            ErrorCode.AUTHENTICATION_ERROR,
            "Se requiere un token de acceso",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )
    payload = decode_token(credentials.credentials, settings, "access")
    user = await AuthRepository(uow.session).get_by_id(UUID(payload.sub))
    if user is None or not user.is_active:
        raise AppError(
            ErrorCode.AUTHENTICATION_ERROR,
            "Usuario no válido o inactivo",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )
    return user


UserDep = Annotated[User, Depends(get_current_user)]


class RoleChecker:
    """Restringe un endpoint a los roles indicados."""

    def __init__(self, allowed_roles: tuple[str, ...]) -> None:
        self.allowed_roles = set(allowed_roles)

    async def __call__(self, user: UserDep) -> User:
        """Verifica que el usuario tenga al menos uno de los roles permitidos."""
        user_roles = {role.name for role in user.roles}
        if not user_roles.intersection(self.allowed_roles):
            raise AppError(
                ErrorCode.AUTHORIZATION_ERROR,
                "El usuario no tiene permisos para esta operación",
                status_code=status.HTTP_403_FORBIDDEN,
            )
        return user
