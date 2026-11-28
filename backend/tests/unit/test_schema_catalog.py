"""Pruebas del catálogo de esquema y del cargador `demo`."""

from __future__ import annotations

from decimal import Decimal
from types import SimpleNamespace

import pytest
from app.core.config import Settings
from app.core.errors import AppError, ErrorCode
from app.modules.schema_catalog.repository import _as_bool, _kind, _string_list
from app.modules.schema_catalog.schemas import ColumnInfo, IndexInfo, KeyInfo, TableInfo
from app.modules.schema_catalog.service import SchemaCatalogService
from seeds.demo_seed import money

settings = Settings(_env_file=None)


class FakeSchemaRepository:
    """Repositorio de catálogo en memoria."""

    def __init__(self) -> None:
        self.tables = [
            TableInfo(name="orders", kind="table"),
            TableInfo(name="v_sales_daily", kind="view"),
        ]
        self.columns = [
            ColumnInfo(
                name="id",
                data_type="bigint",
                is_nullable=False,
                is_primary_key=True,
                is_foreign_key=False,
                default="nextval('demo.orders_id_seq')",
                foreign_table=None,
            )
        ]
        self.keys = [
            KeyInfo(name="pk_orders", kind="primary_key", columns=["id"], foreign_table=None)
        ]
        self.indexes = [IndexInfo(name="ix_orders", columns=["id"], is_unique=False)]

    async def list_tables(self) -> list[TableInfo]:
        """Devuelve las relaciones simuladas."""
        return self.tables

    async def list_columns(self, table: str) -> list[ColumnInfo]:
        """Devuelve columnas simuladas."""
        del table
        return self.columns

    async def list_keys(self, table: str) -> list[KeyInfo]:
        """Devuelve claves simuladas."""
        del table
        return self.keys

    async def list_indexes(self, table: str) -> list[IndexInfo]:
        """Devuelve índices simulados."""
        del table
        return self.indexes


def build_service() -> tuple[SchemaCatalogService, FakeSchemaRepository]:
    """Construye el servicio con unidad de trabajo simulada."""
    uow = SimpleNamespace(session=object())
    service = SchemaCatalogService(uow, settings)
    repository = FakeSchemaRepository()
    service.repository = repository
    return service, repository


async def test_list_tables_returns_catalog() -> None:
    """El servicio lista tablas y vistas del esquema."""
    service, _repository = build_service()

    tables = await service.list_tables()

    assert [table.name for table in tables] == ["orders", "v_sales_daily"]


async def test_describe_table_combines_metadata() -> None:
    """El detalle agrega columnas, claves e índices."""
    service, _repository = build_service()

    detail = await service.describe_table("orders")

    assert detail.kind == "table"
    assert detail.columns[0].is_primary_key
    assert detail.keys[0].name == "pk_orders"
    assert detail.indexes[0].name == "ix_orders"


@pytest.mark.parametrize("name", ["orders; DROP TABLE users", "", "demo.orders", "orders-1"])
async def test_describe_table_rejects_invalid_identifier(name: str) -> None:
    """Los identificadores inválidos se rechazan antes de consultar la base."""
    service, _repository = build_service()

    with pytest.raises(AppError) as exc_info:
        await service.describe_table(name)

    assert exc_info.value.code == ErrorCode.NOT_FOUND


async def test_describe_table_rejects_unknown_table() -> None:
    """Una relación inexistente produce error 404."""
    service, _repository = build_service()

    with pytest.raises(AppError) as exc_info:
        await service.describe_table("secret")

    assert exc_info.value.code == ErrorCode.NOT_FOUND


async def test_list_columns_keys_and_indexes() -> None:
    """Los endpoints parciales delegan en el repositorio validando la tabla."""
    service, _repository = build_service()

    assert (await service.list_columns("orders"))[0].name == "id"
    assert (await service.list_keys("orders"))[0].kind == "primary_key"
    assert (await service.list_indexes("orders"))[0].is_unique is False


@pytest.mark.parametrize(
    ("value", "expected"),
    [("YES", True), ("NO", False), (True, True), (False, False), ("t", True)],
)
def test_as_bool(value: object, expected: bool) -> None:
    """Las banderas del catálogo se interpretan de forma consistente."""
    assert _as_bool(value) is expected


def test_string_list_normalizes_arrays() -> None:
    """Los arrays de PostgreSQL llegan como lista o texto."""
    assert _string_list(["customer_id", "order_date"]) == ["customer_id", "order_date"]
    assert _string_list("{customer_id,order_date}") == ["customer_id", "order_date"]
    assert _string_list(None) == []


def test_kind_maps_relation_codes() -> None:
    """Los códigos `relkind` se traducen al esquema público."""
    assert _kind("r") == "table"
    assert _kind("v") == "view"
    assert _kind("m") == "materialized_view"


def test_money_rounds_like_postgres_numeric() -> None:
    """Los importes se redondean a dos decimales."""
    assert money(12.345) == Decimal("12.35")
    assert money("7.1") == Decimal("7.10")
