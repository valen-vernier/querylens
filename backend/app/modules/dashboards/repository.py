"""Persistencia de dashboards y widgets."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import col, func, select

from app.db.models import Dashboard, DashboardWidget
from app.modules.dashboards.schemas import (
    DashboardCreate,
    DashboardUpdate,
    WidgetCreate,
    WidgetUpdate,
)


class DashboardsRepository:
    """Operaciones de persistencia del módulo de dashboards."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def list_dashboards(
        self, owner_id: UUID, limit: int, offset: int
    ) -> tuple[list[Dashboard], int]:
        """Devuelve una página de dashboards del propietario y el total."""
        condition = col(Dashboard.owner_id) == owner_id
        rows = await self.session.execute(
            select(Dashboard)
            .where(condition)
            .order_by(col(Dashboard.updated_at).desc())
            .limit(limit)
            .offset(offset)
        )
        total = await self.session.execute(
            select(func.count()).select_from(Dashboard).where(condition)
        )
        return list(rows.scalars().all()), int(total.scalar_one())

    async def get_dashboard(self, owner_id: UUID, dashboard_id: UUID) -> Dashboard | None:
        """Busca un dashboard propiedad del usuario."""
        result = await self.session.execute(
            select(Dashboard).where(
                col(Dashboard.id) == dashboard_id,
                col(Dashboard.owner_id) == owner_id,
            )
        )
        return result.scalars().one_or_none()

    async def create_dashboard(self, owner_id: UUID, request: DashboardCreate) -> Dashboard:
        """Crea un dashboard sin hacer commit."""
        dashboard = Dashboard(
            owner_id=owner_id,
            title=request.title,
            description=request.description,
            layout=request.layout,
            grid_columns=request.grid_columns,
            row_height=request.row_height,
        )
        self.session.add(dashboard)
        return dashboard

    def update_dashboard(self, dashboard: Dashboard, request: DashboardUpdate) -> None:
        """Aplica una actualización parcial al dashboard."""
        if request.title is not None:
            dashboard.title = request.title
        if request.description is not None:
            dashboard.description = request.description
        if request.layout is not None:
            dashboard.layout = request.layout
        if request.grid_columns is not None:
            dashboard.grid_columns = request.grid_columns
        if request.row_height is not None:
            dashboard.row_height = request.row_height

    async def delete_dashboard(self, dashboard: Dashboard) -> None:
        """Elimina un dashboard sin hacer commit."""
        await self.session.delete(dashboard)

    async def list_widgets(self, dashboard_id: UUID) -> list[DashboardWidget]:
        """Devuelve los widgets de un dashboard ordenados por posición."""
        result = await self.session.execute(
            select(DashboardWidget)
            .where(col(DashboardWidget.dashboard_id) == dashboard_id)
            .order_by(col(DashboardWidget.position))
        )
        return list(result.scalars().all())

    async def get_widget(self, dashboard_id: UUID, widget_id: UUID) -> DashboardWidget | None:
        """Busca un widget dentro de un dashboard."""
        result = await self.session.execute(
            select(DashboardWidget).where(
                col(DashboardWidget.id) == widget_id,
                col(DashboardWidget.dashboard_id) == dashboard_id,
            )
        )
        return result.scalars().one_or_none()

    async def create_widget(self, dashboard_id: UUID, request: WidgetCreate) -> DashboardWidget:
        """Crea un widget sin hacer commit."""
        widget = DashboardWidget(
            dashboard_id=dashboard_id,
            title=request.title,
            widget_type=request.widget_type,
            sql=request.sql,
            config=request.config,
            axes=request.axes,
            position=request.position,
            width=request.width,
            height=request.height,
        )
        self.session.add(widget)
        return widget

    def update_widget(self, widget: DashboardWidget, request: WidgetUpdate) -> None:
        """Aplica una actualización parcial al widget."""
        if request.title is not None:
            widget.title = request.title
        if request.widget_type is not None:
            widget.widget_type = request.widget_type
        if request.sql is not None:
            widget.sql = request.sql
        if request.config is not None:
            widget.config = request.config
        if request.axes is not None:
            widget.axes = request.axes
        if request.position is not None:
            widget.position = request.position
        if request.width is not None:
            widget.width = request.width
        if request.height is not None:
            widget.height = request.height

    async def delete_widget(self, widget: DashboardWidget) -> None:
        """Elimina un widget sin hacer commit."""
        await self.session.delete(widget)
