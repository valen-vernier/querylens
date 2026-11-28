"""Casos de uso de registro, login y roles."""

from __future__ import annotations

from uuid import UUID

from fastapi import status

from app.core.config import Settings
from app.core.errors import AppError, ErrorCode
from app.db.models import Role, User
from app.db.uow import UnitOfWork
from app.modules.auth.passwords import hash_password, verify_password
from app.modules.auth.repository import AuthRepository
from app.modules.auth.schemas import (
    LoginRequest,
    RefreshRequest,
    RegisterRequest,
    StoredUser,
    TokenResponse,
    UserRead,
    user_to_read,
)
from app.modules.auth.tokens import create_token, decode_token

DEFAULT_ROLES = ("viewer", "analyst", "admin")


class AuthService:
    """Coordina autenticación y autorización sobre la unidad de trabajo."""

    def __init__(self, uow: UnitOfWork, settings: Settings) -> None:
        self.uow = uow
        self.settings = settings
        self.repository = AuthRepository(uow.session)

    async def register(self, request: RegisterRequest) -> UserRead:
        """Crea un usuario con el rol viewer por defecto."""
        email = str(request.email).lower()
        if await self.repository.get_by_email(email) is not None:
            raise AppError(
                ErrorCode.CONFLICT,
                "El correo ya está registrado",
                status_code=status.HTTP_409_CONFLICT,
            )
        await self._ensure_roles()
        viewer = await self.repository.get_role("viewer")
        user = User(
            email=email,
            hashed_password=hash_password(request.password),
            roles=[viewer] if viewer else [],
        )
        await self.repository.add(user)
        await self.uow.commit()
        return user_to_read(user)

    async def login(self, request: LoginRequest) -> TokenResponse:
        """Verifica credenciales y devuelve tokens de acceso y refresco."""
        user = await self.repository.get_by_email(str(request.email).lower())
        if (
            user is None
            or not user.is_active
            or not verify_password(request.password, user.hashed_password)
        ):
            raise AppError(
                ErrorCode.AUTHENTICATION_ERROR,
                "Credenciales inválidas",
                status_code=status.HTTP_401_UNAUTHORIZED,
            )
        stored = StoredUser(id=user.id, roles=tuple(role.name for role in user.roles))
        return TokenResponse(
            access_token=create_token(stored, "access", self.settings),
            refresh_token=create_token(stored, "refresh", self.settings),
        )

    async def refresh(self, request: RefreshRequest) -> TokenResponse:
        """Renueva los tokens validando el refresco y los roles actuales del usuario."""
        payload = decode_token(request.refresh_token, self.settings, "refresh")
        user = await self.repository.get_by_id(UUID(payload.sub))
        if user is None or not user.is_active:
            raise AppError(
                ErrorCode.AUTHENTICATION_ERROR,
                "Usuario no válido o inactivo",
                status_code=status.HTTP_401_UNAUTHORIZED,
            )
        stored = StoredUser(id=user.id, roles=tuple(role.name for role in user.roles))
        return TokenResponse(
            access_token=create_token(stored, "access", self.settings),
            refresh_token=create_token(stored, "refresh", self.settings),
        )

    async def _ensure_roles(self) -> None:
        """Crea los roles internos que aún no existan."""
        created = False
        for name in DEFAULT_ROLES:
            if await self.repository.get_role(name) is None:
                await self.repository.add(Role(name=name))
                created = True
        if created:
            await self.uow.flush()
