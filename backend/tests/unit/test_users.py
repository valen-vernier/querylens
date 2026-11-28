"""Pruebas del módulo de usuarios y asignación de roles."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from app.core.errors import AppError, ErrorCode
from app.db.models import Role, User
from app.modules.users.schemas import RoleAssignment
from app.modules.users.service import UsersService
from pydantic import ValidationError


class FakeUsersRepository:
    """Repositorio en memoria para el servicio de usuarios."""

    def __init__(self) -> None:
        self.user = User(
            id=uuid4(),
            email="user@example.com",
            hashed_password="hash",
            roles=[Role(id=1, name="viewer")],
        )
        self.available_roles = [
            Role(id=1, name="viewer"),
            Role(id=2, name="analyst"),
            Role(id=3, name="admin"),
        ]

    async def list_users(self) -> list[User]:
        """Devuelve el usuario simulado."""
        return [self.user]

    async def get_by_id(self, user_id: object) -> User | None:
        """Devuelve el usuario cuando coincide el identificador."""
        return self.user if self.user.id == user_id else None

    async def get_roles(self, names: tuple[str, ...]) -> list[Role]:
        """Devuelve los roles disponibles cuyo nombre coincide."""
        return [role for role in self.available_roles if role.name in names]


def build_service() -> tuple[UsersService, FakeUsersRepository]:
    """Construye un servicio con unidad de trabajo simulada."""
    uow = SimpleNamespace(session=object(), commit=AsyncMock())
    service = UsersService(uow)
    repository = FakeUsersRepository()
    service.repository = repository
    return service, repository


async def test_list_users_returns_public_profiles() -> None:
    """El listado devuelve perfiles sin datos sensibles."""
    service, _repository = build_service()

    users = await service.list_users()

    assert users[0].email == "user@example.com"
    assert users[0].roles == ["viewer"]


async def test_get_user_returns_not_found_for_unknown_id() -> None:
    """Un identificador inexistente produce error 404."""
    service, _repository = build_service()

    with pytest.raises(AppError) as exc_info:
        await service.get_user(uuid4())

    assert exc_info.value.code == ErrorCode.NOT_FOUND


async def test_replace_roles_updates_user() -> None:
    """La asignación de roles sustituye los anteriores."""
    service, repository = build_service()

    result = await service.replace_roles(
        repository.user.id, RoleAssignment(roles=["analyst", "admin"])
    )

    assert result.roles == ["admin", "analyst"]
    assert {role.name for role in repository.user.roles} == {"analyst", "admin"}


async def test_replace_roles_rejects_missing_role_row() -> None:
    """No se pueden asignar roles válidos que falten en la base."""
    service, repository = build_service()
    repository.available_roles = [
        role for role in repository.available_roles if role.name != "admin"
    ]

    with pytest.raises(AppError) as exc_info:
        await service.replace_roles(repository.user.id, RoleAssignment(roles=["admin"]))

    assert exc_info.value.code == ErrorCode.VALIDATION_ERROR


async def test_replace_roles_rejects_unknown_user() -> None:
    """No se pueden cambiar roles de un usuario inexistente."""
    service, _repository = build_service()

    with pytest.raises(AppError) as exc_info:
        await service.replace_roles(uuid4(), RoleAssignment(roles=["viewer"]))

    assert exc_info.value.code == ErrorCode.NOT_FOUND


@pytest.mark.parametrize(
    "roles",
    [["viewer", "viewer"], ["owner"], []],
)
def test_role_assignment_rejects_invalid_values(roles: list[str]) -> None:
    """El esquema valida unicidad, valores permitidos y longitud."""
    with pytest.raises(ValidationError):
        RoleAssignment(roles=roles)
