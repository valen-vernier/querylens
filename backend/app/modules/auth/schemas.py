"""Esquemas de entrada y salida del módulo de autenticación."""

from __future__ import annotations

from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.db.models import User


class RegisterRequest(BaseModel):
    """Datos necesarios para crear un usuario."""

    email: EmailStr
    password: str = Field(min_length=8, max_length=72)


class LoginRequest(BaseModel):
    """Credenciales de acceso."""

    email: EmailStr
    password: str = Field(min_length=8, max_length=72)


class TokenResponse(BaseModel):
    """Par de tokens emitidos tras autenticar."""

    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class RefreshRequest(BaseModel):
    """Token de refresco enviado para renovar el acceso."""

    refresh_token: str = Field(min_length=1)


class UserRead(BaseModel):
    """Representación pública de un usuario."""

    id: UUID
    email: EmailStr
    is_active: bool
    roles: list[str]


def user_to_read(user: User) -> UserRead:
    """Convierte un modelo persistente en su representación pública."""
    return UserRead(
        id=user.id,
        email=user.email,
        is_active=user.is_active,
        roles=sorted(role.name for role in user.roles),
    )


class StoredUser(BaseModel):
    """Datos mínimos necesarios para construir un token."""

    model_config = ConfigDict(frozen=True)

    id: UUID
    roles: tuple[str, ...]
