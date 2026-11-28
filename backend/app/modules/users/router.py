"""Rutas HTTP de gestión de usuarios."""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends

from app.db.dependencies import UowDep
from app.db.models import User
from app.modules.auth.dependencies import RoleChecker
from app.modules.auth.schemas import UserRead
from app.modules.users.schemas import RoleAssignment
from app.modules.users.service import UsersService

router = APIRouter(prefix="/users", tags=["users"])

admin_only = RoleChecker(("admin",))
any_user = RoleChecker(("viewer", "analyst", "admin"))


def get_users_service(uow: UowDep) -> UsersService:
    """Construye el servicio de usuarios del request."""
    return UsersService(uow)


UsersServiceDep = Annotated[UsersService, Depends(get_users_service)]


@router.get("", response_model=list[UserRead])
async def list_users(
    _admin: Annotated[User, Depends(admin_only)],
    service: UsersServiceDep,
) -> list[UserRead]:
    """Lista usuarios; solo disponible para administradores."""
    return await service.list_users()


@router.get("/me", response_model=UserRead)
async def me(user: Annotated[User, Depends(any_user)]) -> UserRead:
    """Devuelve el perfil del usuario autenticado."""
    return UserRead(
        id=user.id,
        email=user.email,
        is_active=user.is_active,
        roles=sorted(role.name for role in user.roles),
    )


@router.patch("/{user_id}/roles", response_model=UserRead)
async def replace_roles(
    user_id: UUID,
    assignment: RoleAssignment,
    _admin: Annotated[User, Depends(admin_only)],
    service: UsersServiceDep,
) -> UserRead:
    """Reemplaza los roles de un usuario; solo disponible para administradores."""
    return await service.replace_roles(user_id, assignment)
