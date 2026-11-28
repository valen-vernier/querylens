"""Acceso a datos de usuarios y roles."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import SQLModel, col, select

from app.db.models import Role, User


class AuthRepository:
    """Operaciones de persistencia necesarias para autenticación y RBAC."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_email(self, email: str) -> User | None:
        """Busca un usuario por correo con sus roles cargados."""
        result = await self.session.execute(select(User).where(col(User.email) == email.lower()))
        user = result.scalars().one_or_none()
        if user is not None:
            await self.session.refresh(user, attribute_names=["roles"])
        return user

    async def get_by_id(self, user_id: UUID) -> User | None:
        """Busca un usuario por identificador con sus roles cargados."""
        result = await self.session.execute(select(User).where(col(User.id) == user_id))
        user = result.scalars().one_or_none()
        if user is not None:
            await self.session.refresh(user, attribute_names=["roles"])
        return user

    async def get_role(self, name: str) -> Role | None:
        """Busca un rol por nombre."""
        result = await self.session.execute(select(Role).where(col(Role.name) == name))
        return result.scalars().one_or_none()

    async def add(self, entity: SQLModel) -> None:
        """Registra una entidad en la sesión sin hacer commit."""
        self.session.add(entity)
