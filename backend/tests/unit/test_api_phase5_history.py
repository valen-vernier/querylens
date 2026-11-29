"""Pruebas HTTP del historial y las consultas guardadas de Fase 5."""

from __future__ import annotations

from collections.abc import AsyncIterator
from datetime import UTC, datetime
from uuid import uuid4

import httpx
import pytest
from app.core.errors import AppError, ErrorCode
from app.db.models import Role, User
from app.main import app
from app.modules.auth.dependencies import get_current_user
from app.modules.execution.schemas import ChartSuggestion
from app.modules.history.router import get_history_service
from app.modules.history.schemas import (
    HistoryList,
    HistoryRead,
    SavedQueryCreate,
    SavedQueryList,
    SavedQueryRead,
    SavedQueryUpdate,
)
from app.modules.sql.schemas import SqlExecuteResponse
from fastapi import status


class FakeHistoryService:
    """Servicio de historial simulado."""

    async def list_history(self, user_id: object, limit: int, offset: int) -> HistoryList:
        """Devuelve una lista fija."""
        del user_id, limit, offset
        row = self._history_row()
        return HistoryList(items=[row], total=1)

    async def get_history(self, user_id: object, history_id: object) -> HistoryRead:
        """Devuelve un registro fijo."""
        del user_id, history_id
        return self._history_row()

    async def list_saved(self, user_id: object, limit: int, offset: int) -> SavedQueryList:
        """Devuelve una lista fija."""
        del user_id, limit, offset
        return SavedQueryList(items=[self._saved_row()], total=1)

    async def create_saved(self, user_id: object, request: SavedQueryCreate) -> SavedQueryRead:
        """Devuelve la consulta creada."""
        del user_id
        row = self._saved_row()
        row.name = request.name
        row.question = request.question
        row.tags = request.tags
        row.visibility = request.visibility
        return row

    async def get_saved(self, user_id: object, saved_id: object) -> SavedQueryRead:
        """Devuelve una consulta guardada fija."""
        del user_id, saved_id
        return self._saved_row()

    async def update_saved(
        self, user_id: object, saved_id: object, request: SavedQueryUpdate
    ) -> SavedQueryRead:
        """Devuelve la consulta actualizada."""
        del user_id, saved_id
        row = self._saved_row()
        if request.name is not None:
            row.name = request.name
        return row

    async def delete_saved(self, user_id: object, saved_id: object) -> None:
        """No hace nada en la prueba."""
        del user_id, saved_id

    async def execute_saved(
        self, user_id: object, saved_id: object, limit: int | None, explain: bool
    ) -> SqlExecuteResponse:
        """Devuelve un resultado fijo."""
        del user_id, saved_id, limit, explain
        return SqlExecuteResponse(
            sql="SELECT 1 LIMIT 100",
            columns=["answer"],
            rows=[{"answer": 1}],
            row_count=1,
            duration_ms=1,
            chart=ChartSuggestion(kind="metric", y="answer"),
        )

    def _history_row(self) -> HistoryRead:
        """Construye un registro de historial."""
        now = datetime.now(UTC)
        return HistoryRead(
            id=uuid4(),
            question="¿Cuántas ventas?",
            generated_sql="SELECT 1 LIMIT 100",
            status="done",
            duration_ms=5,
            error_message=None,
            created_at=now,
            finished_at=now,
        )

    def _saved_row(self) -> SavedQueryRead:
        """Construye una consulta guardada."""
        now = datetime.now(UTC)
        return SavedQueryRead(
            id=uuid4(),
            user_id=uuid4(),
            name="Ventas",
            sql="SELECT * FROM demo.orders LIMIT 5",
            description=None,
            question="¿Cuántas ventas?",
            tags=["ventas"],
            visibility="private",
            created_at=now,
            updated_at=now,
        )


class NotFoundHistoryService(FakeHistoryService):
    """Servicio que simula un recurso inexistente."""

    async def get_history(self, user_id: object, history_id: object) -> HistoryRead:
        """Lanza un error 404 de dominio."""
        del user_id, history_id
        raise AppError(
            ErrorCode.NOT_FOUND,
            "No se encontró la consulta",
            status_code=status.HTTP_404_NOT_FOUND,
        )


@pytest.fixture
async def client() -> AsyncIterator[httpx.AsyncClient]:
    """Cliente HTTP en memoria con overrides limpios."""
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as http_client:
        yield http_client
    app.dependency_overrides.clear()


@pytest.fixture(autouse=True)
def auth_overrides() -> None:
    """Fuerza un usuario viewer para todas las pruebas del módulo."""
    user = User(
        id=uuid4(),
        email="viewer@example.com",
        hashed_password="hash",
        roles=[Role(id=1, name="viewer")],
    )
    app.dependency_overrides[get_current_user] = lambda: user
    app.dependency_overrides[get_history_service] = lambda: FakeHistoryService()


async def test_viewer_can_list_history(client: httpx.AsyncClient) -> None:
    """Un viewer puede consultar su historial."""
    response = await client.get("/api/v1/history")

    assert response.status_code == status.HTTP_200_OK
    assert response.json()["total"] == 1


async def test_viewer_can_save_query(client: httpx.AsyncClient) -> None:
    """Un viewer puede guardar consultas."""
    response = await client.post(
        "/api/v1/queries",
        json={"name": "Ventas", "sql": "SELECT * FROM demo.orders LIMIT 5"},
    )

    assert response.status_code == status.HTTP_201_CREATED
    assert response.json()["name"] == "Ventas"


async def test_viewer_can_save_query_with_phase7_metadata(client: httpx.AsyncClient) -> None:
    """La API expone pregunta, etiquetas y visibilidad al guardar."""
    response = await client.post(
        "/api/v1/queries",
        json={
            "name": "Ventas compartidas",
            "sql": "SELECT * FROM demo.orders LIMIT 5",
            "question": "¿Cuántas ventas?",
            "tags": ["ventas", "mensual"],
            "visibility": "shared",
        },
    )

    assert response.status_code == status.HTTP_201_CREATED
    assert response.json()["question"] == "¿Cuántas ventas?"
    assert response.json()["tags"] == ["ventas", "mensual"]
    assert response.json()["visibility"] == "shared"


async def test_viewer_can_execute_saved_query(client: httpx.AsyncClient) -> None:
    """Un viewer puede ejecutar sus consultas guardadas."""
    response = await client.post(
        f"/api/v1/queries/{uuid4()}/execute", json={"limit": 10, "explain": False}
    )

    assert response.status_code == status.HTTP_200_OK
    assert response.json()["sql"] == "SELECT 1 LIMIT 100"


async def test_not_found_uses_unified_envelope(client: httpx.AsyncClient) -> None:
    """Un historial inexistente devuelve el formato de error único."""
    app.dependency_overrides[get_history_service] = lambda: NotFoundHistoryService()

    response = await client.get(f"/api/v1/history/{uuid4()}")

    assert response.status_code == status.HTTP_404_NOT_FOUND
    assert response.json()["error"]["code"] == "not_found"
