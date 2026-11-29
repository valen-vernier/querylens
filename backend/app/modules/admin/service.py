"""Caso de uso de métricas administrativas."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.selectable import Select
from sqlmodel import col

from app.db.models import AuditLog, Dashboard, DashboardWidget, QueryHistory, SavedQuery, User
from app.db.uow import UnitOfWork
from app.modules.admin.schemas import AdminMetrics


class AdminMetricsService:
    """Consulta indicadores agregados para el panel de administración."""

    def __init__(self, uow: UnitOfWork) -> None:
        self.session: AsyncSession = uow.session

    async def _count(self, statement: Select[tuple[int]]) -> int:
        """Devuelve el escalar de una consulta de conteo."""
        result = await self.session.execute(statement)
        return int(result.scalar_one())

    async def get_metrics(self) -> AdminMetrics:
        """Calcula los conteos actuales del esquema `app`."""
        users = await self._count(select(func.count()).select_from(User))
        active_users = await self._count(
            select(func.count()).select_from(User).where(col(User.is_active).is_(True))
        )
        query_history = await self._count(select(func.count()).select_from(QueryHistory))
        failed_queries = await self._count(
            select(func.count())
            .select_from(QueryHistory)
            .where(col(QueryHistory.status) == "error")
        )
        saved_queries = await self._count(select(func.count()).select_from(SavedQuery))
        shared_queries = await self._count(
            select(func.count())
            .select_from(SavedQuery)
            .where(col(SavedQuery.visibility) == "shared")
        )
        dashboards = await self._count(select(func.count()).select_from(Dashboard))
        widgets = await self._count(select(func.count()).select_from(DashboardWidget))
        audit_events = await self._count(select(func.count()).select_from(AuditLog))
        return AdminMetrics(
            users=users,
            active_users=active_users,
            query_history=query_history,
            failed_queries=failed_queries,
            saved_queries=saved_queries,
            shared_queries=shared_queries,
            dashboards=dashboards,
            widgets=widgets,
            audit_events=audit_events,
        )
