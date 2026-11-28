"""Pruebas de contraseñas, tokens y servicios de autenticación."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import jwt
import pytest
from app.core.config import Settings
from app.core.errors import AppError, ErrorCode
from app.db.models import Role, User
from app.modules.auth.passwords import hash_password, verify_password
from app.modules.auth.schemas import (
    LoginRequest,
    RefreshRequest,
    RegisterRequest,
    StoredUser,
    user_to_read,
)
from app.modules.auth.service import AuthService
from app.modules.auth.tokens import create_token, decode_token


class FakeAuthRepository:
    """Repositorio en memoria para pruebas del servicio."""

    def __init__(self) -> None:
        self.roles: dict[str, Role] = {}
        self.users: dict[str, User] = {}

    async def get_by_email(self, email: str) -> User | None:
        """Busca por correo normalizado."""
        return self.users.get(email.lower())

    async def get_by_id(self, user_id: object) -> User | None:
        """Busca por identificador."""
        return next((user for user in self.users.values() if user.id == user_id), None)

    async def get_role(self, name: str) -> Role | None:
        """Busca un rol por nombre."""
        return self.roles.get(name)

    async def add(self, entity: object) -> None:
        """Guarda usuarios y roles simulados."""
        if isinstance(entity, Role) and entity.name:
            self.roles[entity.name] = entity
        elif isinstance(entity, User):
            self.users[entity.email.lower()] = entity


def build_service() -> tuple[AuthService, FakeAuthRepository]:
    """Construye un servicio con dependencias simuladas."""
    settings = Settings(_env_file=None, jwt_secret_key="clave-de-prueba-larga-y-segura-123456")
    uow = SimpleNamespace(session=object(), commit=AsyncMock(), flush=AsyncMock())
    service = AuthService(uow, settings)
    repository = FakeAuthRepository()
    service.repository = repository
    return service, repository


def test_password_hash_and_verification() -> None:
    """El hash no revela la contraseña y la verifica correctamente."""
    hashed = hash_password("contraseña-segura")

    assert hashed != "contraseña-segura"
    assert verify_password("contraseña-segura", hashed)
    assert not verify_password("incorrecta", hashed)


def test_token_round_trip() -> None:
    """Un token emitido se decodifica con su tipo esperado."""
    settings = Settings(_env_file=None, jwt_secret_key="clave-de-prueba-larga-y-segura-123456")
    user_id = uuid4()
    token = create_token(StoredUser(id=user_id, roles=("viewer",)), "access", settings)

    payload = decode_token(token, settings, "access")

    assert payload.sub == str(user_id)
    assert payload.roles == ["viewer"]


def test_token_type_mismatch_is_rejected() -> None:
    """Un token de refresco no sirve como token de acceso."""
    settings = Settings(_env_file=None, jwt_secret_key="clave-de-prueba-larga-y-segura-123456")
    token = create_token(StoredUser(id=uuid4(), roles=()), "refresh", settings)

    with pytest.raises(AppError) as exc_info:
        decode_token(token, settings, "access")

    assert exc_info.value.code == ErrorCode.AUTHENTICATION_ERROR


def test_tampered_token_is_rejected() -> None:
    """Un token modificado no pasa la verificación."""
    settings = Settings(_env_file=None, jwt_secret_key="clave-de-prueba-larga-y-segura-123456")

    with pytest.raises(AppError):
        decode_token("token.invalido", settings, "access")


async def test_register_creates_user_with_viewer_role() -> None:
    """El registro crea los roles internos y asigna viewer."""
    service, repository = build_service()

    result = await service.register(
        RegisterRequest(email="Usuario@Example.com", password="contraseña-segura")
    )

    assert result.email == "usuario@example.com"
    assert result.roles == ["viewer"]
    assert set(repository.roles) == {"viewer", "analyst", "admin"}


async def test_register_rejects_duplicate_email() -> None:
    """No se pueden registrar dos usuarios con el mismo correo."""
    service, _repository = build_service()
    request = RegisterRequest(email="user@example.com", password="contraseña-segura")
    await service.register(request)

    with pytest.raises(AppError) as exc_info:
        await service.register(request)

    assert exc_info.value.code == ErrorCode.CONFLICT


async def test_login_returns_tokens_for_valid_credentials() -> None:
    """El login devuelve tokens cuando las credenciales son correctas."""
    service, _repository = build_service()
    await service.register(RegisterRequest(email="user@example.com", password="contraseña-segura"))

    tokens = await service.login(
        LoginRequest(email="user@example.com", password="contraseña-segura")
    )

    claims = jwt.decode(
        tokens.access_token,
        "clave-de-prueba-larga-y-segura-123456",
        algorithms=["HS256"],
    )

    assert tokens.token_type == "bearer"
    assert claims["type"] == "access"


async def test_login_rejects_invalid_password() -> None:
    """Una contraseña incorrecta produce error de autenticación."""
    service, _repository = build_service()
    await service.register(RegisterRequest(email="user@example.com", password="contraseña-segura"))

    with pytest.raises(AppError) as exc_info:
        await service.login(LoginRequest(email="user@example.com", password="incorrecta"))

    assert exc_info.value.code == ErrorCode.AUTHENTICATION_ERROR


async def test_refresh_rotates_tokens_with_current_roles() -> None:
    """El refresco emite tokens nuevos con los roles vigentes en base de datos."""
    service, _repository = build_service()
    await service.register(RegisterRequest(email="user@example.com", password="contraseña-segura"))
    tokens = await service.login(
        LoginRequest(email="user@example.com", password="contraseña-segura")
    )

    refreshed = await service.refresh(RefreshRequest(refresh_token=tokens.refresh_token))
    claims = jwt.decode(
        refreshed.access_token,
        "clave-de-prueba-larga-y-segura-123456",
        algorithms=["HS256"],
    )

    refreshed_refresh = jwt.decode(
        refreshed.refresh_token,
        "clave-de-prueba-larga-y-segura-123456",
        algorithms=["HS256"],
    )

    assert claims["roles"] == ["viewer"]
    assert refreshed_refresh["type"] == "refresh"


async def test_refresh_rejects_access_token() -> None:
    """Un token de acceso no puede usarse para refrescar la sesión."""
    service, _repository = build_service()
    await service.register(RegisterRequest(email="user@example.com", password="contraseña-segura"))
    tokens = await service.login(
        LoginRequest(email="user@example.com", password="contraseña-segura")
    )

    with pytest.raises(AppError) as exc_info:
        await service.refresh(RefreshRequest(refresh_token=tokens.access_token))

    assert exc_info.value.code == ErrorCode.AUTHENTICATION_ERROR


async def test_refresh_rejects_inactive_user() -> None:
    """Un usuario inactivo no puede renovar su sesión."""
    service, repository = build_service()
    await service.register(RegisterRequest(email="user@example.com", password="contraseña-segura"))
    tokens = await service.login(
        LoginRequest(email="user@example.com", password="contraseña-segura")
    )
    user = await repository.get_by_email("user@example.com")
    assert user is not None
    user.is_active = False

    with pytest.raises(AppError) as exc_info:
        await service.refresh(RefreshRequest(refresh_token=tokens.refresh_token))

    assert exc_info.value.code == ErrorCode.AUTHENTICATION_ERROR


def test_user_to_read_sorts_roles() -> None:
    """La representación pública ordena los roles."""
    user = User(
        id=uuid4(),
        email="user@example.com",
        hashed_password="hash",
        roles=[Role(id=2, name="admin"), Role(id=1, name="viewer")],
    )

    result = user_to_read(user)

    assert result.roles == ["admin", "viewer"]
