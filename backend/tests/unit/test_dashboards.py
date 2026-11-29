"""Pruebas del servicio de dashboards y widgets."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest
from app.core.config import Settings
from app.core.errors import AppError, ErrorCode
from app.modules.dashboards.schemas import (
    DashboardCreate,
    WidgetBatchRequest,
    WidgetCreate,
    WidgetUpdate,
)
from app.modules.dashboards.service import DashboardsService
from app.modules.execution.schemas import ChartSuggestion, ExecutionResult

settings = Settings(_env_file=None)


def dashboard_row() -> SimpleNamespace:
    """Construye un dashboard simulado."""
    now = datetime.now(UTC)
    return SimpleNamespace(
        id=uuid4(),
        owner_id=uuid4(),
        title="Ventas",
        description=None,
        layout={},
        grid_columns=12,
        row_height=80,
        created_at=now,
        updated_at=now,
    )


def widget_row(dashboard_id: object) -> SimpleNamespace:
    """Construye un widget simulado."""
    return SimpleNamespace(
        id=uuid4(),
        dashboard_id=dashboard_id,
        title="Ingresos",
        widget_type="bar",
        sql="SELECT * FROM demo.orders LIMIT 5",
        config={},
        axes={},
        position=0,
        width=6,
        height=4,
        created_at=datetime.now(UTC),
    )


class FakeDashboardsRepository:
    """Repositorio simulado de dashboards."""

    def __init__(self, dashboards: list[SimpleNamespace] | None = None) -> None:
        self.dashboards = dashboards or []
        self.widgets: list[SimpleNamespace] = []
        self.deleted_widgets: list[SimpleNamespace] = []

    async def list_dashboards(
        self, owner_id: object, limit: int, offset: int
    ) -> tuple[list[SimpleNamespace], int]:
        """Devuelve los dashboards simulados."""
        del owner_id, limit, offset
        return self.dashboards, len(self.dashboards)

    async def get_dashboard(self, owner_id: object, dashboard_id: object) -> SimpleNamespace | None:
        """Busca un dashboard por identificador."""
        del owner_id
        return next((row for row in self.dashboards if row.id == dashboard_id), None)

    async def create_dashboard(self, owner_id: object, request: DashboardCreate) -> SimpleNamespace:
        """Crea un dashboard simulado."""
        row = dashboard_row()
        row.title = request.title
        row.description = request.description
        row.layout = request.layout
        row.grid_columns = request.grid_columns
        row.row_height = request.row_height
        self.dashboards.append(row)
        return row

    def update_dashboard(self, dashboard: SimpleNamespace, request: object) -> None:
        """Aplica cambios al dashboard simulado."""
        if getattr(request, "title", None) is not None:
            dashboard.title = request.title
        if getattr(request, "layout", None) is not None:
            dashboard.layout = request.layout
        if getattr(request, "grid_columns", None) is not None:
            dashboard.grid_columns = request.grid_columns
        if getattr(request, "row_height", None) is not None:
            dashboard.row_height = request.row_height

    async def delete_dashboard(self, dashboard: SimpleNamespace) -> None:
        """Elimina el dashboard simulado."""
        self.dashboards.remove(dashboard)

    async def list_widgets(self, dashboard_id: object) -> list[SimpleNamespace]:
        """Devuelve los widgets del dashboard."""
        return [row for row in self.widgets if row.dashboard_id == dashboard_id]

    async def get_widget(self, dashboard_id: object, widget_id: object) -> SimpleNamespace | None:
        """Busca un widget por identificador."""
        return next(
            (
                row
                for row in self.widgets
                if row.dashboard_id == dashboard_id and row.id == widget_id
            ),
            None,
        )

    async def create_widget(self, dashboard_id: object, request: WidgetCreate) -> SimpleNamespace:
        """Crea un widget simulado."""
        row = widget_row(dashboard_id)
        row.title = request.title
        row.widget_type = request.widget_type
        row.sql = request.sql
        row.axes = request.axes
        row.position = request.position
        row.width = request.width
        row.height = request.height
        self.widgets.append(row)
        return row

    def update_widget(self, widget: SimpleNamespace, request: WidgetUpdate) -> None:
        """Aplica cambios al widget simulado."""
        if request.title is not None:
            widget.title = request.title
        if request.sql is not None:
            widget.sql = request.sql
        if request.axes is not None:
            widget.axes = request.axes
        if request.position is not None:
            widget.position = request.position
        if request.width is not None:
            widget.width = request.width
        if request.height is not None:
            widget.height = request.height

    async def delete_widget(self, widget: SimpleNamespace) -> None:
        """Registra la eliminación del widget."""
        self.deleted_widgets.append(widget)


class FakeAuditRepository:
    """Auditoría simulada."""

    def __init__(self) -> None:
        self.actions: list[str] = []

    async def add_audit(self, **kwargs: object) -> None:
        """Registra la acción."""
        self.actions.append(str(kwargs.get("action")))


class FakeExecutor:
    """Ejecutor simulado."""

    async def execute(
        self, sql: str, _settings: Settings, explain: bool = False
    ) -> ExecutionResult:
        """Devuelve un resultado fijo."""
        return ExecutionResult(
            columns=["id"],
            rows=[{"id": 1}],
            row_count=1,
            duration_ms=1,
            chart=ChartSuggestion(kind="bar", x="status", y="id"),
            explain=["Seq Scan"] if explain else None,
        )


def build_service(
    dashboards: list[SimpleNamespace] | None = None,
) -> tuple[DashboardsService, FakeDashboardsRepository, FakeAuditRepository, AsyncMock]:
    """Construye el servicio con dependencias simuladas."""
    commit = AsyncMock()
    service = DashboardsService(
        SimpleNamespace(session=MagicMock(), commit=commit),  # type: ignore[arg-type]
        settings,
        FakeExecutor(),  # type: ignore[arg-type]
    )
    repository = FakeDashboardsRepository(dashboards)
    audit = FakeAuditRepository()
    service.repository = repository  # type: ignore[assignment]
    service.audit_repository = audit  # type: ignore[assignment]
    return service, repository, audit, commit


async def test_get_dashboard_includes_widgets() -> None:
    """El detalle del dashboard incluye sus widgets."""
    dashboard = dashboard_row()
    service, repository, _, _ = build_service([dashboard])
    repository.widgets.append(widget_row(dashboard.id))

    result = await service.get_dashboard(uuid4(), dashboard.id)

    assert result.title == "Ventas"
    assert len(result.widgets) == 1
    assert result.widgets[0].widget_type == "bar"


async def test_create_dashboard_commits() -> None:
    """Crear un dashboard confirma la transacción."""
    service, _, _, commit = build_service()

    result = await service.create_dashboard(
        uuid4(), DashboardCreate(title="Nuevo", layout={"columns": 2})
    )

    assert result.title == "Nuevo"
    assert result.layout == {"columns": 2}
    commit.assert_awaited_once()


async def test_get_missing_dashboard_is_not_found() -> None:
    """Un dashboard ajeno devuelve 404."""
    service, _, _, _ = build_service()

    with pytest.raises(AppError) as exc_info:
        await service.get_dashboard(uuid4(), uuid4())

    assert exc_info.value.code == ErrorCode.NOT_FOUND


async def test_create_widget_validates_sql() -> None:
    """Crear un widget valida la SQL antes de persistirla."""
    dashboard = dashboard_row()
    service, repository, _, commit = build_service([dashboard])

    result = await service.create_widget(
        uuid4(),
        dashboard.id,
        WidgetCreate(title="Ventas", widget_type="bar", sql="SELECT * FROM demo.orders LIMIT 5"),
    )

    assert result.title == "Ventas"
    assert len(repository.widgets) == 1
    commit.assert_awaited_once()


async def test_create_widget_rejects_malicious_sql() -> None:
    """Una SQL peligrosa no se guarda en un widget."""
    dashboard = dashboard_row()
    service, repository, _, _ = build_service([dashboard])

    with pytest.raises(AppError) as exc_info:
        await service.create_widget(
            uuid4(),
            dashboard.id,
            WidgetCreate(title="Evil", widget_type="table", sql="DROP TABLE demo.orders"),
        )

    assert exc_info.value.code == ErrorCode.INVALID_SQL
    assert repository.widgets == []


async def test_update_widget_applies_changes() -> None:
    """La actualización parcial del widget respeta la nueva SQL."""
    dashboard = dashboard_row()
    widget = widget_row(dashboard.id)
    service, repository, _, commit = build_service([dashboard])
    repository.widgets.append(widget)

    result = await service.update_widget(
        uuid4(),
        dashboard.id,
        widget.id,
        WidgetUpdate(title="Cambio", sql="SELECT 1 LIMIT 10", position=3),
    )

    assert result.title == "Cambio"
    assert result.sql == "SELECT 1 LIMIT 10"
    assert result.position == 3
    commit.assert_awaited_once()


async def test_execute_widget_audits_and_commits() -> None:
    """Ejecutar un widget registra auditoría y confirma."""
    dashboard = dashboard_row()
    widget = widget_row(dashboard.id)
    service, repository, audit, commit = build_service([dashboard])
    repository.widgets.append(widget)

    result = await service.execute_widget(uuid4(), dashboard.id, widget.id, 5, True)

    assert result.sql.endswith("LIMIT 5")
    assert result.explain == ["Seq Scan"]
    assert audit.actions == ["execute_widget"]
    commit.assert_awaited_once()


async def test_create_widget_persists_grid_and_axes() -> None:
    """La creación de widgets conserva tamaño, posición y ejes."""
    dashboard = dashboard_row()
    service, repository, _, _ = build_service([dashboard])

    result = await service.create_widget(
        dashboard.owner_id,
        dashboard.id,
        WidgetCreate(
            title="Ingresos",
            widget_type="line",
            sql="SELECT 1 FROM demo.orders LIMIT 5",
            axes={"x": "order_date", "y": "total"},
            position=2,
            width=4,
            height=3,
        ),
    )

    assert result.axes == {"x": "order_date", "y": "total"}
    assert result.width == 4
    assert result.height == 3
    assert repository.widgets[0].position == 2


async def test_execute_dashboard_isolates_errors_and_caches_results() -> None:
    """La ejecución concurrente aísla errores y reutiliza la caché TTL."""
    dashboard = dashboard_row()
    valid = widget_row(dashboard.id)
    malicious = widget_row(dashboard.id)
    malicious.sql = "DROP TABLE demo.orders"
    service, repository, audit, commit = build_service([dashboard])
    repository.widgets = [valid, malicious]
    service.cache.clear()

    first = await service.execute_dashboard(
        dashboard.owner_id,
        ["viewer"],
        dashboard.id,
        WidgetBatchRequest(limit=5),
    )

    assert [item.status for item in first.items] == ["ok", "error"]
    assert first.items[0].cached is False
    assert first.items[1].error is not None
    assert first.items[1].error.code.value == "invalid_sql"
    assert commit.await_count == 1

    second = await service.execute_dashboard(
        dashboard.owner_id,
        ["viewer"],
        dashboard.id,
        WidgetBatchRequest(limit=5),
    )

    assert second.items[0].cached is True
    assert len(audit.actions) == 4
    service.cache.clear()


async def test_execute_dashboard_timeout_is_isolated() -> None:
    """Un widget lento se reporta como error sin bloquear al resto."""
    dashboard = dashboard_row()
    service, repository, _, _ = build_service([dashboard])
    repository.widgets = [widget_row(dashboard.id)]
    service.settings = Settings(_env_file=None, widget_timeout_seconds=0.001)

    class SlowExecutor(FakeExecutor):
        """Ejecutor que siempre excede el timeout configurado."""

        async def execute(
            self, sql: str, settings: Settings, explain: bool = False
        ) -> ExecutionResult:
            await asyncio.sleep(0.02)
            return await super().execute(sql, settings, explain)

    service.executor = SlowExecutor()  # type: ignore[assignment]
    service.cache.clear()

    result = await service.execute_dashboard(
        dashboard.owner_id,
        ["viewer"],
        dashboard.id,
        WidgetBatchRequest(limit=5),
    )

    assert result.items[0].status == "error"
    assert result.items[0].error is not None
    assert result.items[0].error.code.value == "execution_error"
    service.cache.clear()


def test_cache_key_includes_user_and_roles() -> None:
    """La clave de caché diferencia usuarios y roles efectivos."""
    user_id = uuid4()
    base = DashboardsService._cache_key(user_id, ["viewer"], "SELECT 1", False)

    assert base == DashboardsService._cache_key(user_id, ["viewer"], "SELECT 1", False)
    assert base != DashboardsService._cache_key(user_id, ["analyst"], "SELECT 1", False)
    assert base != DashboardsService._cache_key(uuid4(), ["viewer"], "SELECT 1", False)
    assert base != DashboardsService._cache_key(user_id, ["viewer"], "SELECT 1", True)
