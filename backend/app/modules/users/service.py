"""Casos de uso de consulta y administración de usuarios."""

from __future__ import annotations

from uuid import UUID

from fastapi import status

from app.core.errors import AppError, ErrorCode
from app.db.uow import UnitOfWork
from app.modules.auth.schemas import UserRead, user_to_read
from app.modules.users.repository import UsersRepository
from app.modules.users.schemas import RoleAssignment


class UsersService:
    """Coordina la lectura de usuarios y la asignación de roles."""

    def __init__(self, uow: UnitOfWork) -> None:
        self.uow = uow
        self.repository = UsersRepository(uow.session)

    async def list_users(self) -> list[UserRead]:
        """Devuelve el listado público de usuarios."""
        return [user_to_read(user) for user in await self.repository.list_users()]

    async def get_user(self, user_id: UUID) -> UserRead:
        """Devuelve un usuario por identificador o falla con 404."""
        user = await self.repository.get_by_id(user_id)
        if user is None:
            raise AppError(
                ErrorCode.NOT_FOUND,
                "Usuario no encontrado",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        return user_to_read(user)

    async def replace_roles(self, user_id: UUID, assignment: RoleAssignment) -> UserRead:
        """Sustituye los roles de un usuario por los indicados."""
        user = await self.repository.get_by_id(user_id)
        if user is None:
            raise AppError(
                ErrorCode.NOT_FOUND,
                "Usuario no encontrado",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        roles = await self.repository.get_roles(tuple(assignment.roles))
        if len(roles) != len(assignment.roles):
            raise AppError(
                ErrorCode.VALIDATION_ERROR,
                "Uno de los roles indicados no existe",
            )
        user.roles = roles
        await self.uow.commit()
        return user_to_read(user)
