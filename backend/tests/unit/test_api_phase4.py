"""Pruebas HTTP del endpoint de ejecución manual de Fase 4."""

from __future__ import annotations

from collections.abc import AsyncIterator
from uuid import uuid4

import httpx
import pytest
from app.db.models import Role, User
from app.main import app
from app.modules.auth.dependencies import get_current_user
from app.modules.execution.schemas import ChartSuggestion
from app.modules.sql.router import get_sql_service
from app.modules.sql.schemas import SqlExecuteRequest, SqlExecuteResponse
from fastapi import status


class FakeSqlService:
    """Servicio de SQL manual simulado."""

    async def execute(self, request: SqlExecuteRequest) -> SqlExecuteResponse:
        """Devuelve un resultado fijo."""
        return SqlExecuteResponse(
            sql=request.sql,
            columns=["answer"],
            rows=[{"answer": 1}],
            row_count=1,
            duration_ms=1,
            chart=ChartSuggestion(kind="metric", y="answer"),
        )


def user_with_role(role_id: int, name: str) -> User:
    """Construye un usuario con un único rol."""
    return User(
        id=uuid4(),
        email=f"{name}@example.com",
        hashed_password="hash",
        roles=[Role(id=role_id, name=name)],
    )


@pytest.fixture
async def client() -> AsyncIterator[httpx.AsyncClient]:
    """Cliente HTTP en memoria con overrides limpios."""
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as http_client:
        yield http_client
    app.dependency_overrides.clear()


async def test_analyst_can_execute_validated_sql(client: httpx.AsyncClient) -> None:
    """Un analyst recibe el resultado y la sugerencia de gráfico."""
    app.dependency_overrides[get_current_user] = lambda: user_with_role(2, "analyst")
    app.dependency_overrides[get_sql_service] = lambda: FakeSqlService()

    response = await client.post(
        "/api/v1/sql/execute", json={"sql": "SELECT 1 AS answer", "explain": True}
    )

    assert response.status_code == status.HTTP_200_OK
    body = response.json()
    assert body["sql"] == "SELECT 1 AS answer"
    assert body["chart"] == {"kind": "metric", "x": None, "y": "answer"}


async def test_viewer_cannot_execute_manual_sql(client: httpx.AsyncClient) -> None:
    """Un viewer recibe 403 porque no puede enviar SQL manual."""
    app.dependency_overrides[get_current_user] = lambda: user_with_role(1, "viewer")
    app.dependency_overrides[get_sql_service] = lambda: FakeSqlService()

    response = await client.post("/api/v1/sql/execute", json={"sql": "SELECT 1"})

    assert response.status_code == status.HTTP_403_FORBIDDEN
