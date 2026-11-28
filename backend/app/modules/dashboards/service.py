"""Casos de uso de dashboards, widgets y ejecución de paneles."""

from __future__ import annotations

from typing import NoReturn
from uuid import UUID

from fastapi import status

from app.core.config import Settings
from app.core.errors import AppError, ErrorCode
from app.db.models import Dashboard
from app.db.uow import UnitOfWork
from app.modules.ask.repository import AskRepository
from app.modules.dashboards.repository import DashboardsRepository
from app.modules.dashboards.schemas import (
    DashboardCreate,
    DashboardDetail,
    DashboardRead,
    DashboardUpdate,
    WidgetCreate,
    WidgetRead,
    WidgetUpdate,
)
from app.modules.execution.executor import QueryExecutor
from app.modules.sql.schemas import SqlExecuteResponse
from app.modules.sql_guard.validator import validate_sql


class DashboardsService:
    """Gestiona dashboards propiedad de los usuarios."""

    def __init__(
        self, uow: UnitOfWork, settings: Settings, executor: QueryExecutor | None = None
    ) -> None:
        self.uow = uow
        self.settings = settings
        self.repository = DashboardsRepository(uow.session)
        self.audit_repository = AskRepository(uow.session)
        self.executor = executor or QueryExecutor()

    async def list_dashboards(self, owner_id: UUID, limit: int, offset: int) -> list[DashboardRead]:
        """Devuelve una página de dashboards del propietario."""
        rows, _total = await self.repository.list_dashboards(owner_id, limit, offset)
        return [DashboardRead.model_validate(row) for row in rows]

    async def get_dashboard(self, owner_id: UUID, dashboard_id: UUID) -> DashboardDetail:
        """Devuelve un dashboard con sus widgets."""
        dashboard = await self.repository.get_dashboard(owner_id, dashboard_id)
        if dashboard is None:
            self._not_found("dashboard")
        widgets = await self.repository.list_widgets(dashboard.id)
        detail = DashboardRead.model_validate(dashboard)
        return DashboardDetail(
            **detail.model_dump(),
            widgets=[WidgetRead.model_validate(widget) for widget in widgets],
        )

    async def create_dashboard(self, owner_id: UUID, request: DashboardCreate) -> DashboardRead:
        """Crea un dashboard vacío."""
        dashboard = await self.repository.create_dashboard(owner_id, request)
        await self.uow.commit()
        return DashboardRead.model_validate(dashboard)

    async def update_dashboard(
        self, owner_id: UUID, dashboard_id: UUID, request: DashboardUpdate
    ) -> DashboardRead:
        """Actualiza un dashboard propiedad del usuario."""
        dashboard = await self.repository.get_dashboard(owner_id, dashboard_id)
        if dashboard is None:
            self._not_found("dashboard")
        self.repository.update_dashboard(dashboard, request)
        await self.uow.commit()
        return DashboardRead.model_validate(dashboard)

    async def delete_dashboard(self, owner_id: UUID, dashboard_id: UUID) -> None:
        """Elimina un dashboard y sus widgets en cascada."""
        dashboard = await self.repository.get_dashboard(owner_id, dashboard_id)
        if dashboard is None:
            self._not_found("dashboard")
        await self.repository.delete_dashboard(dashboard)
        await self.uow.commit()

    async def list_widgets(self, owner_id: UUID, dashboard_id: UUID) -> list[WidgetRead]:
        """Devuelve los widgets de un dashboard propiedad del usuario."""
        dashboard = await self._owned_dashboard(owner_id, dashboard_id)
        widgets = await self.repository.list_widgets(dashboard.id)
        return [WidgetRead.model_validate(widget) for widget in widgets]

    async def create_widget(
        self, owner_id: UUID, dashboard_id: UUID, request: WidgetCreate
    ) -> WidgetRead:
        """Valida la SQL y añade un widget al dashboard."""
        dashboard = await self._owned_dashboard(owner_id, dashboard_id)
        validate_sql(request.sql, self.settings)
        widget = await self.repository.create_widget(dashboard.id, request)
        await self.uow.commit()
        return WidgetRead.model_validate(widget)

    async def update_widget(
        self, owner_id: UUID, dashboard_id: UUID, widget_id: UUID, request: WidgetUpdate
    ) -> WidgetRead:
        """Actualiza un widget validando una nueva SQL si se envía."""
        dashboard = await self._owned_dashboard(owner_id, dashboard_id)
        widget = await self.repository.get_widget(dashboard.id, widget_id)
        if widget is None:
            self._not_found("widget")
        if request.sql is not None:
            validate_sql(request.sql, self.settings)
        self.repository.update_widget(widget, request)
        await self.uow.commit()
        return WidgetRead.model_validate(widget)

    async def delete_widget(self, owner_id: UUID, dashboard_id: UUID, widget_id: UUID) -> None:
        """Elimina un widget del dashboard."""
        dashboard = await self._owned_dashboard(owner_id, dashboard_id)
        widget = await self.repository.get_widget(dashboard.id, widget_id)
        if widget is None:
            self._not_found("widget")
        await self.repository.delete_widget(widget)
        await self.uow.commit()

    async def execute_widget(
        self,
        owner_id: UUID,
        dashboard_id: UUID,
        widget_id: UUID,
        limit: int | None,
        explain: bool,
    ) -> SqlExecuteResponse:
        """Ejecuta la SQL de un widget con el guardián y el executor seguros."""
        dashboard = await self._owned_dashboard(owner_id, dashboard_id)
        widget = await self.repository.get_widget(dashboard.id, widget_id)
        if widget is None:
            self._not_found("widget")
        validated = validate_sql(widget.sql, self.settings, limit)
        result = await self.executor.execute(validated.sql, self.settings, explain)
        await self.audit_repository.add_audit(
            user_id=owner_id,
            resource_id=str(widget.id),
            action="execute_widget",
            success=True,
            details={"dashboard_id": str(dashboard.id), "tables": list(validated.tables)},
        )
        await self.uow.commit()
        return SqlExecuteResponse(sql=validated.sql, **result.model_dump())

    async def _owned_dashboard(self, owner_id: UUID, dashboard_id: UUID) -> Dashboard:
        """Garantiza que el dashboard pertenezca al usuario."""
        dashboard = await self.repository.get_dashboard(owner_id, dashboard_id)
        if dashboard is None:
            self._not_found("dashboard")
        return dashboard

    def _not_found(self, resource: str) -> NoReturn:
        """Lanza un error 404 para un recurso no propiedad del usuario."""
        raise AppError(
            ErrorCode.NOT_FOUND,
            f"No se encontró el {resource} solicitado",
            status_code=status.HTTP_404_NOT_FOUND,
        )
