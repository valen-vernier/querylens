"""Pruebas HTTP de las métricas administrativas de Fase 9."""

from __future__ import annotations

from collections.abc import AsyncIterator
from uuid import uuid4

import httpx
import pytest
from app.db.models import Role, User
from app.main import app
from app.modules.admin.router import get_admin_metrics_service
from app.modules.admin.schemas import AdminMetrics
from app.modules.auth.dependencies import get_current_user
from fastapi import status


class FakeAdminMetricsService:
    """Servicio de métricas simulado."""

    async def get_metrics(self) -> AdminMetrics:
        """Devuelve un conjunto fijo de indicadores."""
        return AdminMetrics(
            users=3,
            active_users=2,
            query_history=10,
            failed_queries=1,
            saved_queries=4,
            shared_queries=2,
            dashboards=2,
            widgets=5,
            audit_events=8,
        )


def make_user(role_name: str) -> User:
    """Construye un usuario con un rol determinado."""
    return User(
        id=uuid4(),
        email=f"{role_name}@example.com",
        hashed_password="hash",
        roles=[Role(id=1, name=role_name)],
    )


@pytest.fixture
async def client() -> AsyncIterator[httpx.AsyncClient]:
    """Cliente HTTP en memoria con overrides limpios."""
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as http_client:
        yield http_client
    app.dependency_overrides.clear()


async def test_admin_can_read_metrics(client: httpx.AsyncClient) -> None:
    """Un administrador obtiene las métricas agregadas."""
    app.dependency_overrides[get_current_user] = lambda: make_user("admin")
    app.dependency_overrides[get_admin_metrics_service] = lambda: FakeAdminMetricsService()

    response = await client.get("/api/v1/admin/metrics")

    assert response.status_code == status.HTTP_200_OK
    assert response.json()["users"] == 3
    assert response.json()["widgets"] == 5


async def test_viewer_cannot_read_metrics(client: httpx.AsyncClient) -> None:
    """Un viewer recibe 403 al intentar leer métricas."""
    app.dependency_overrides[get_current_user] = lambda: make_user("viewer")
    app.dependency_overrides[get_admin_metrics_service] = lambda: FakeAdminMetricsService()

    response = await client.get("/api/v1/admin/metrics")

    assert response.status_code == status.HTTP_403_FORBIDDEN
