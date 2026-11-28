"""Pruebas HTTP de los endpoints de Fase 2."""

from __future__ import annotations

from collections.abc import AsyncIterator
from uuid import UUID, uuid4

import httpx
import pytest
from app.db.models import Role, User
from app.main import app
from app.modules.ask.router import get_ask_service
from app.modules.ask.schemas import AskRequest, AskResponse
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.router import get_auth_service
from app.modules.auth.schemas import (
    LoginRequest,
    RefreshRequest,
    RegisterRequest,
    TokenResponse,
    UserRead,
)
from app.modules.users.router import get_users_service
from fastapi import status


class FakeAskService:
    """Servicio de consulta simulado."""

    def __init__(self) -> None:
        self.user_id: UUID | None = None

    async def ask(self, user_id: UUID, request: AskRequest) -> AskResponse:
        """Devuelve una respuesta fija y recuerda el usuario."""
        self.user_id = user_id
        return AskResponse(
            id=uuid4(),
            question=request.question,
            generated_sql="SELECT 1 AS answer",
            limit=request.limit or 100,
            columns=["answer"],
            rows=[{"answer": 1}],
            row_count=1,
            duration_ms=1,
        )


class FakeAuthService:
    """Servicio de autenticación simulado."""

    async def register(self, request: RegisterRequest) -> UserRead:
        """Devuelve un usuario registrado."""
        return UserRead(id=uuid4(), email=request.email, is_active=True, roles=["viewer"])

    async def login(self, request: LoginRequest) -> TokenResponse:
        """Devuelve tokens fijos."""
        del request
        return TokenResponse(access_token="access-token", refresh_token="refresh-token")

    async def refresh(self, request: RefreshRequest) -> TokenResponse:
        """Devuelve tokens rotados."""
        del request
        return TokenResponse(access_token="new-access", refresh_token="new-refresh")


class FakeUsersService:
    """Servicio de usuarios simulado."""

    async def list_users(self) -> list[UserRead]:
        """Devuelve un listado fijo."""
        return [UserRead(id=uuid4(), email="user@example.com", is_active=True, roles=["viewer"])]


def admin_user() -> User:
    """Construye un usuario autenticado con rol admin."""
    return User(
        id=uuid4(),
        email="admin@example.com",
        hashed_password="hash",
        roles=[Role(id=3, name="admin")],
    )


@pytest.fixture
async def client() -> AsyncIterator[httpx.AsyncClient]:
    """Cliente HTTP en memoria con overrides limpios."""
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as http_client:
        yield http_client
    app.dependency_overrides.clear()


def fake_user() -> User:
    """Construye un usuario autenticado con rol viewer."""
    return User(
        id=uuid4(),
        email="user@example.com",
        hashed_password="hash",
        roles=[Role(id=1, name="viewer")],
    )


async def test_ask_endpoint_returns_response_for_allowed_role(client: httpx.AsyncClient) -> None:
    """Un usuario viewer puede usar el endpoint de consulta."""
    user = fake_user()
    service = FakeAskService()
    app.dependency_overrides[get_current_user] = lambda: user
    app.dependency_overrides[get_ask_service] = lambda: service

    response = await client.post("/ask", json={"question": "dame un número"})

    assert response.status_code == status.HTTP_200_OK
    assert response.json()["generated_sql"] == "SELECT 1 AS answer"
    assert service.user_id == user.id


async def test_auth_me_returns_public_profile(client: httpx.AsyncClient) -> None:
    """El perfil autenticado se serializa sin datos sensibles."""
    user = fake_user()
    app.dependency_overrides[get_current_user] = lambda: user

    response = await client.get("/auth/me")

    assert response.status_code == status.HTTP_200_OK
    assert response.json()["email"] == "user@example.com"
    assert response.json()["roles"] == ["viewer"]
    assert "hashed_password" not in response.json()


async def test_login_endpoint_uses_service(client: httpx.AsyncClient) -> None:
    """El endpoint de login devuelve los tokens del servicio."""
    app.dependency_overrides[get_auth_service] = lambda: FakeAuthService()

    response = await client.post(
        "/auth/login", json={"email": "user@example.com", "password": "contraseña-segura"}
    )

    assert response.status_code == status.HTTP_200_OK
    assert response.json()["access_token"] == "access-token"


async def test_refresh_endpoint_uses_service(client: httpx.AsyncClient) -> None:
    """El endpoint de refresco devuelve los tokens renovados."""
    app.dependency_overrides[get_auth_service] = lambda: FakeAuthService()

    response = await client.post("/auth/refresh", json={"refresh_token": "refresh-token"})

    assert response.status_code == status.HTTP_200_OK
    assert response.json()["access_token"] == "new-access"


async def test_viewer_cannot_list_users(client: httpx.AsyncClient) -> None:
    """Un viewer recibe 403 al intentar listar usuarios."""
    app.dependency_overrides.clear()
    app.dependency_overrides[get_current_user] = lambda: fake_user()

    response = await client.get("/users")

    assert response.status_code == status.HTTP_403_FORBIDDEN
    assert response.json()["error"]["code"] == "authorization_error"


async def test_admin_can_list_users(client: httpx.AsyncClient) -> None:
    """Un admin puede listar usuarios a través del servicio."""
    app.dependency_overrides.clear()
    app.dependency_overrides[get_current_user] = lambda: admin_user()
    app.dependency_overrides[get_users_service] = lambda: FakeUsersService()

    response = await client.get("/users")

    assert response.status_code == status.HTTP_200_OK
    assert response.json()[0]["roles"] == ["viewer"]


async def test_validation_errors_use_unified_envelope(client: httpx.AsyncClient) -> None:
    """Los errores 422 usan el formato unificado."""
    response = await client.post("/auth/register", json={})

    assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
    assert response.json()["error"]["code"] == "validation_error"
