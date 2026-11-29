"""Casos de uso de dashboards, widgets y ejecución de paneles."""

from __future__ import annotations

import asyncio
from collections.abc import Sequence
from hashlib import sha256
from typing import NoReturn
from uuid import UUID

from fastapi import status

from app.core.cache import TTLCache
from app.core.config import Settings
from app.core.errors import AppError, ErrorBody, ErrorCode
from app.db.models import Dashboard, DashboardWidget
from app.db.uow import UnitOfWork
from app.modules.ask.repository import AskRepository
from app.modules.dashboards.repository import DashboardsRepository
from app.modules.dashboards.schemas import (
    DashboardCreate,
    DashboardDataResponse,
    DashboardDetail,
    DashboardRead,
    DashboardUpdate,
    WidgetBatchRequest,
    WidgetCreate,
    WidgetExecutionItem,
    WidgetRead,
    WidgetUpdate,
)
from app.modules.execution.executor import QueryExecutor
from app.modules.sql.schemas import SqlExecuteResponse
from app.modules.sql_guard.validator import validate_sql

dashboard_cache: TTLCache[SqlExecuteResponse] = TTLCache()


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
        self.cache = dashboard_cache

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
        roles: Sequence[str] | None = None,
    ) -> SqlExecuteResponse:
        """Ejecuta la SQL de un widget con guardián, cache TTL y auditoría."""
        dashboard = await self._owned_dashboard(owner_id, dashboard_id)
        widget = await self.repository.get_widget(dashboard.id, widget_id)
        if widget is None:
            self._not_found("widget")
        validated = validate_sql(widget.sql, self.settings, limit)
        key = (
            self._cache_key(owner_id, roles, validated.sql, explain) if roles is not None else None
        )
        cached = self.cache.get(key) if key is not None else None
        if cached is not None:
            await self.audit_repository.add_audit(
                user_id=owner_id,
                resource_id=str(widget.id),
                action="execute_widget",
                success=True,
                details={
                    "dashboard_id": str(dashboard.id),
                    "tables": list(validated.tables),
                    "cached": True,
                },
            )
            await self.uow.commit()
            return cached
        result = await self.executor.execute(validated.sql, self.settings, explain)
        response = SqlExecuteResponse(sql=validated.sql, **result.model_dump())
        if key is not None:
            self.cache.set(key, response, self.settings.dashboard_cache_ttl_seconds)
        await self.audit_repository.add_audit(
            user_id=owner_id,
            resource_id=str(widget.id),
            action="execute_widget",
            success=True,
            details={
                "dashboard_id": str(dashboard.id),
                "tables": list(validated.tables),
                "cached": False,
            },
        )
        await self.uow.commit()
        return response

    async def execute_dashboard(
        self,
        owner_id: UUID,
        roles: Sequence[str],
        dashboard_id: UUID,
        request: WidgetBatchRequest,
    ) -> DashboardDataResponse:
        """Ejecuta todos los widgets en paralelo, con timeout y errores aislados."""
        dashboard = await self._owned_dashboard(owner_id, dashboard_id)
        widgets = await self.repository.list_widgets(dashboard.id)
        timeout = request.timeout_seconds or self.settings.widget_timeout_seconds
        audits: list[dict[str, object]] = []

        async def execute_one(widget: DashboardWidget) -> WidgetExecutionItem:
            identifier = widget.id
            title = str(widget.title)
            try:
                validated = validate_sql(widget.sql, self.settings, request.limit)
                key = self._cache_key(owner_id, roles, validated.sql, request.explain)
                cached = self.cache.get(key)
                if cached is not None:
                    audits.append(
                        self._audit_details(
                            dashboard.id, identifier, list(validated.tables), cached=True
                        )
                    )
                    return WidgetExecutionItem(
                        widget_id=identifier, title=title, status="ok", data=cached, cached=True
                    )
                result = await asyncio.wait_for(
                    self.executor.execute(validated.sql, self.settings, request.explain),
                    timeout=timeout,
                )
                response = SqlExecuteResponse(sql=validated.sql, **result.model_dump())
                self.cache.set(key, response, self.settings.dashboard_cache_ttl_seconds)
                audits.append(
                    self._audit_details(
                        dashboard.id, identifier, list(validated.tables), cached=False
                    )
                )
                return WidgetExecutionItem(
                    widget_id=identifier, title=title, status="ok", data=response
                )
            except AppError as exc:
                error = ErrorBody(code=exc.code, message=exc.message, details=exc.details)
                audits.append(self._error_audit_details(dashboard.id, identifier, error))
                return WidgetExecutionItem(
                    widget_id=identifier, title=title, status="error", error=error
                )
            except TimeoutError:
                error = ErrorBody(
                    code=ErrorCode.EXECUTION_ERROR,
                    message="El widget superó el tiempo límite",
                    details={"timeout_seconds": timeout},
                )
                audits.append(self._error_audit_details(dashboard.id, identifier, error))
                return WidgetExecutionItem(
                    widget_id=identifier, title=title, status="error", error=error
                )
            except Exception as exc:
                error = ErrorBody(
                    code=ErrorCode.INTERNAL_ERROR,
                    message="No se pudo ejecutar el widget",
                    details={"reason": type(exc).__name__},
                )
                audits.append(self._error_audit_details(dashboard.id, identifier, error))
                return WidgetExecutionItem(
                    widget_id=identifier, title=title, status="error", error=error
                )

        results = await asyncio.gather(
            *(execute_one(widget) for widget in widgets), return_exceptions=True
        )
        items: list[WidgetExecutionItem] = []
        for widget, value in zip(widgets, results, strict=True):
            if isinstance(value, BaseException):
                error = ErrorBody(
                    code=ErrorCode.INTERNAL_ERROR,
                    message="No se pudo ejecutar el widget",
                    details={"reason": type(value).__name__},
                )
                audits.append(self._error_audit_details(dashboard.id, widget.id, error))
                items.append(
                    WidgetExecutionItem(
                        widget_id=widget.id,
                        title=str(widget.title),
                        status="error",
                        error=error,
                    )
                )
            else:
                items.append(value)

        for details in audits:
            await self.audit_repository.add_audit(
                user_id=owner_id,
                resource_id=str(dashboard.id),
                action="execute_dashboard_widget",
                success=details["status"] == "ok",
                details=details,
            )
        await self.uow.commit()
        return DashboardDataResponse(dashboard_id=dashboard.id, items=items)

    @staticmethod
    def _audit_details(
        dashboard_id: UUID,
        widget_id: object,
        tables: list[str],
        cached: bool,
    ) -> dict[str, object]:
        """Construye los detalles de auditoría de un widget ejecutado."""
        return {
            "status": "ok",
            "dashboard_id": str(dashboard_id),
            "widget_id": str(widget_id),
            "tables": tables,
            "cached": cached,
        }

    @staticmethod
    def _error_audit_details(
        dashboard_id: UUID, widget_id: object, error: ErrorBody
    ) -> dict[str, object]:
        """Construye los detalles de auditoría de un widget fallido."""
        return {
            "status": "error",
            "dashboard_id": str(dashboard_id),
            "widget_id": str(widget_id),
            "code": error.code.value,
            "reason": error.message,
        }

    @staticmethod
    def _cache_key(user_id: UUID, roles: Sequence[str], sql: str, explain: bool) -> str:
        """Deriva una clave de caché por SQL, usuario y roles efectivos."""
        normalized_roles = ",".join(sorted(set(roles)))
        payload = f"{user_id}|{normalized_roles}|{sql}|{explain}"
        return sha256(payload.encode("utf-8")).hexdigest()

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
