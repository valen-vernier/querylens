"""Pruebas HTTP de dashboards y widgets de Fase 5."""

from __future__ import annotations

from collections.abc import AsyncIterator
from datetime import UTC, datetime
from uuid import uuid4

import httpx
import pytest
from app.db.models import Role, User
from app.main import app
from app.modules.auth.dependencies import get_current_user
from app.modules.dashboards.router import get_dashboards_service
from app.modules.dashboards.schemas import (
    DashboardCreate,
    DashboardDataResponse,
    DashboardDetail,
    DashboardRead,
    WidgetBatchRequest,
    WidgetCreate,
    WidgetExecutionItem,
    WidgetRead,
    WidgetUpdate,
)
from app.modules.execution.schemas import ChartSuggestion
from app.modules.sql.schemas import SqlExecuteResponse
from fastapi import status


class FakeDashboardsService:
    """Servicio de dashboards simulado."""

    async def list_dashboards(
        self, owner_id: object, limit: int, offset: int
    ) -> list[DashboardRead]:
        """Devuelve un dashboard fijo."""
        del owner_id, limit, offset
        return [self._dashboard()]

    async def create_dashboard(self, owner_id: object, request: DashboardCreate) -> DashboardRead:
        """Devuelve el dashboard creado."""
        del owner_id
        dashboard = self._dashboard()
        dashboard.title = request.title
        return dashboard

    async def get_dashboard(self, owner_id: object, dashboard_id: object) -> DashboardDetail:
        """Devuelve el detalle con un widget."""
        del owner_id, dashboard_id
        return DashboardDetail(**self._dashboard().model_dump(), widgets=[self._widget(uuid4())])

    async def update_dashboard(
        self, owner_id: object, dashboard_id: object, request: object
    ) -> DashboardRead:
        """Devuelve el dashboard actualizado."""
        del owner_id, dashboard_id
        return self._dashboard()

    async def delete_dashboard(self, owner_id: object, dashboard_id: object) -> None:
        """No hace nada en la prueba."""
        del owner_id, dashboard_id

    async def list_widgets(self, owner_id: object, dashboard_id: object) -> list[WidgetRead]:
        """Devuelve un widget fijo."""
        del owner_id, dashboard_id
        return [self._widget(uuid4())]

    async def create_widget(
        self, owner_id: object, dashboard_id: object, request: WidgetCreate
    ) -> WidgetRead:
        """Devuelve el widget creado."""
        del owner_id, dashboard_id
        return self._widget(uuid4(), request.title, request.widget_type)

    async def update_widget(
        self,
        owner_id: object,
        dashboard_id: object,
        widget_id: object,
        request: WidgetUpdate,
    ) -> WidgetRead:
        """Devuelve el widget actualizado."""
        del owner_id, dashboard_id, widget_id
        widget = self._widget(uuid4())
        if request.title is not None:
            widget.title = request.title
        return widget

    async def delete_widget(
        self, owner_id: object, dashboard_id: object, widget_id: object
    ) -> None:
        """No hace nada en la prueba."""
        del owner_id, dashboard_id, widget_id

    async def execute_dashboard(
        self,
        owner_id: object,
        roles: object,
        dashboard_id: object,
        request: WidgetBatchRequest,
    ) -> DashboardDataResponse:
        """Devuelve un resultado agregado fijo."""
        del owner_id, roles, request
        return DashboardDataResponse(
            dashboard_id=dashboard_id,
            items=[
                WidgetExecutionItem(widget_id=uuid4(), title="Ingresos", status="ok", cached=False)
            ],
        )

    async def execute_widget(
        self,
        owner_id: object,
        dashboard_id: object,
        widget_id: object,
        limit: int | None,
        explain: bool,
        roles: object = None,
    ) -> SqlExecuteResponse:
        """Devuelve un resultado fijo."""
        del owner_id, dashboard_id, widget_id, limit, explain, roles
        return SqlExecuteResponse(
            sql="SELECT 1 LIMIT 100",
            columns=["answer"],
            rows=[{"answer": 1}],
            row_count=1,
            duration_ms=1,
            chart=ChartSuggestion(kind="bar", x="status", y="answer"),
        )

    def _dashboard(self) -> DashboardRead:
        """Construye un dashboard fijo."""
        now = datetime.now(UTC)
        return DashboardRead(
            id=uuid4(),
            owner_id=uuid4(),
            title="Ventas",
            description=None,
            layout={},
            created_at=now,
            updated_at=now,
        )

    def _widget(
        self, dashboard_id: object, title: str = "Ingresos", widget_type: str = "bar"
    ) -> WidgetRead:
        """Construye un widget fijo."""
        return WidgetRead(
            id=uuid4(),
            dashboard_id=dashboard_id,
            title=title,
            widget_type=widget_type,
            sql="SELECT * FROM demo.orders LIMIT 5",
            config={},
            position=0,
            created_at=datetime.now(UTC),
        )


@pytest.fixture
async def client() -> AsyncIterator[httpx.AsyncClient]:
    """Cliente HTTP en memoria con overrides limpios."""
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as http_client:
        yield http_client
    app.dependency_overrides.clear()


async def set_user(client: httpx.AsyncClient, role_id: int, role_name: str) -> None:
    """Fuerza un usuario con el rol indicado."""
    del client
    user = User(
        id=uuid4(),
        email=f"{role_name}@example.com",
        hashed_password="hash",
        roles=[Role(id=role_id, name=role_name)],
    )
    app.dependency_overrides[get_current_user] = lambda: user
    app.dependency_overrides[get_dashboards_service] = lambda: FakeDashboardsService()


async def test_viewer_can_read_dashboards(client: httpx.AsyncClient) -> None:
    """Un viewer puede listar dashboards y ejecutar widgets."""
    await set_user(client, 1, "viewer")

    listed = await client.get("/api/v1/dashboards")
    detail = await client.get(f"/api/v1/dashboards/{uuid4()}")
    data = await client.post(
        f"/api/v1/dashboards/{uuid4()}/widgets/{uuid4()}/data", json={"limit": 10}
    )

    assert listed.status_code == status.HTTP_200_OK
    assert detail.status_code == status.HTTP_200_OK
    assert detail.json()["widgets"][0]["widget_type"] == "bar"
    assert data.status_code == status.HTTP_200_OK
    assert data.json()["chart"]["kind"] == "bar"


async def test_viewer_cannot_create_dashboard(client: httpx.AsyncClient) -> None:
    """Un viewer recibe 403 al crear dashboards."""
    await set_user(client, 1, "viewer")

    response = await client.post("/api/v1/dashboards", json={"title": "Ventas"})

    assert response.status_code == status.HTTP_403_FORBIDDEN


async def test_analyst_can_create_dashboard_and_widget(client: httpx.AsyncClient) -> None:
    """Un analyst puede crear dashboards y widgets."""
    await set_user(client, 2, "analyst")

    dashboard = await client.post("/api/v1/dashboards", json={"title": "Ventas"})
    widget = await client.post(
        f"/api/v1/dashboards/{uuid4()}/widgets",
        json={
            "title": "Ingresos",
            "widget_type": "bar",
            "sql": "SELECT * FROM demo.orders LIMIT 5",
        },
    )

    assert dashboard.status_code == status.HTTP_201_CREATED
    assert widget.status_code == status.HTTP_201_CREATED
    assert widget.json()["title"] == "Ingresos"


async def test_viewer_can_execute_dashboard_batch(client: httpx.AsyncClient) -> None:
    """Un viewer puede ejecutar el dashboard agregado sin escribir."""
    await set_user(client, 1, "viewer")

    response = await client.post(
        f"/api/v1/dashboards/{uuid4()}/data",
        json={"limit": 10, "explain": False, "timeout_seconds": 1},
    )

    assert response.status_code == status.HTTP_200_OK
    assert response.json()["items"][0]["status"] == "ok"
