"""Pruebas HTTP de los endpoints del catálogo de esquema."""

from __future__ import annotations

from collections.abc import AsyncIterator
from uuid import uuid4

import httpx
import pytest
from app.db.models import Role, User
from app.main import app
from app.modules.auth.dependencies import get_current_user
from app.modules.schema_catalog.router import get_schema_service
from app.modules.schema_catalog.schemas import (
    ColumnInfo,
    IndexInfo,
    KeyInfo,
    TableDetail,
    TableInfo,
)
from fastapi import status


class FakeSchemaService:
    """Servicio de catálogo simulado."""

    async def list_tables(self) -> list[TableInfo]:
        """Devuelve una tabla y una vista."""
        return [
            TableInfo(name="orders", kind="table"),
            TableInfo(name="v_sales_daily", kind="view"),
        ]

    async def describe_table(self, name: str) -> TableDetail:
        """Devuelve el detalle de la tabla indicada."""
        return TableDetail(
            name=name,
            kind="table",
            columns=[
                ColumnInfo(
                    name="id",
                    data_type="bigint",
                    is_nullable=False,
                    is_primary_key=True,
                    is_foreign_key=False,
                    default=None,
                    foreign_table=None,
                )
            ],
            keys=[
                KeyInfo(name="pk_orders", kind="primary_key", columns=["id"], foreign_table=None)
            ],
            indexes=[IndexInfo(name="ix_orders", columns=["id"], is_unique=False)],
        )


@pytest.fixture
async def client() -> AsyncIterator[httpx.AsyncClient]:
    """Cliente HTTP con dependencias simuladas."""
    app.dependency_overrides[get_current_user] = lambda: User(
        id=uuid4(),
        email="viewer@example.com",
        hashed_password="hash",
        roles=[Role(id=1, name="viewer")],
    )
    app.dependency_overrides[get_schema_service] = lambda: FakeSchemaService()
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as http_client:
        yield http_client
    app.dependency_overrides.clear()


async def test_viewer_can_list_demo_tables(client: httpx.AsyncClient) -> None:
    """Un viewer consulta el catálogo del esquema `demo`."""
    response = await client.get("/api/v1/schema/tables")

    assert response.status_code == status.HTTP_200_OK
    assert response.json()[1]["kind"] == "view"


async def test_table_detail_endpoint(client: httpx.AsyncClient) -> None:
    """El detalle de tabla incluye columnas, claves e índices."""
    response = await client.get("/api/v1/schema/tables/orders")

    assert response.status_code == status.HTTP_200_OK
    assert response.json()["keys"][0]["name"] == "pk_orders"
