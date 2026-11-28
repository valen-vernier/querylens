"""Acceso a datos de usuarios y asignación de roles."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import col, select

from app.db.models import Role, User


class UsersRepository:
    """Operaciones de persistencia del módulo de usuarios."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def list_users(self) -> list[User]:
        """Devuelve todos los usuarios con sus roles cargados."""
        result = await self.session.execute(select(User).order_by(col(User.email)))
        users = list(result.scalars().all())
        for user in users:
            await self.session.refresh(user, attribute_names=["roles"])
        return users

    async def get_by_id(self, user_id: UUID) -> User | None:
        """Busca un usuario por identificador con sus roles cargados."""
        result = await self.session.execute(select(User).where(col(User.id) == user_id))
        user = result.scalars().one_or_none()
        if user is not None:
            await self.session.refresh(user, attribute_names=["roles"])
        return user

    async def get_roles(self, names: tuple[str, ...]) -> list[Role]:
        """Obtiene las filas de roles correspondientes a los nombres indicados."""
        result = await self.session.execute(select(Role).where(col(Role.name).in_(names)))
        return list(result.scalars().all())
