"""Contratos de dashboards y widgets."""

from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.core.errors import ErrorBody
from app.modules.sql.schemas import SqlExecuteResponse

WidgetType = Literal["table", "bar", "line", "pie", "metric"]


class DashboardBase(BaseModel):
    """Datos editables de un dashboard."""

    title: str = Field(min_length=1, max_length=160)
    description: str | None = Field(default=None, max_length=500)
    layout: dict[str, object] = Field(default_factory=dict)
    grid_columns: int = Field(default=12, ge=1, le=24)
    row_height: int = Field(default=80, ge=20, le=400)


class DashboardCreate(DashboardBase):
    """Solicitud de creación de un dashboard."""


class DashboardUpdate(BaseModel):
    """Solicitud de actualización parcial de un dashboard."""

    title: str | None = Field(default=None, min_length=1, max_length=160)
    description: str | None = Field(default=None, max_length=500)
    layout: dict[str, object] | None = None
    grid_columns: int | None = Field(default=None, ge=1, le=24)
    row_height: int | None = Field(default=None, ge=20, le=400)


class DashboardRead(DashboardBase):
    """Dashboard devuelto por la API."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    owner_id: UUID
    created_at: datetime
    updated_at: datetime


class WidgetBase(BaseModel):
    """Datos editables de un widget."""

    title: str = Field(min_length=1, max_length=160)
    widget_type: WidgetType
    sql: str = Field(min_length=1, max_length=5000)
    config: dict[str, object] = Field(default_factory=dict)
    axes: dict[str, object] = Field(default_factory=dict)
    position: int = Field(default=0, ge=0)
    width: int = Field(default=6, ge=1, le=12)
    height: int = Field(default=4, ge=1, le=6)


class WidgetCreate(WidgetBase):
    """Solicitud de creación de un widget."""


class WidgetUpdate(BaseModel):
    """Solicitud de actualización parcial de un widget."""

    title: str | None = Field(default=None, min_length=1, max_length=160)
    widget_type: WidgetType | None = None
    sql: str | None = Field(default=None, min_length=1, max_length=5000)
    config: dict[str, object] | None = None
    axes: dict[str, object] | None = None
    position: int | None = Field(default=None, ge=0)
    width: int | None = Field(default=None, ge=1, le=12)
    height: int | None = Field(default=None, ge=1, le=6)


class WidgetRead(WidgetBase):
    """Widget devuelto por la API."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    dashboard_id: UUID
    created_at: datetime


class DashboardDetail(DashboardRead):
    """Dashboard con sus widgets."""

    widgets: list[WidgetRead]


class WidgetDataRequest(BaseModel):
    """Opciones de ejecución de un widget."""

    limit: int | None = Field(default=None, ge=1, le=1000)
    explain: bool = False


class WidgetBatchRequest(WidgetDataRequest):
    """Opciones de ejecución concurrente de un dashboard."""

    timeout_seconds: float | None = Field(default=None, gt=0, le=60)


class WidgetExecutionItem(BaseModel):
    """Resultado aislado de un widget dentro de un dashboard."""

    widget_id: UUID
    title: str
    status: Literal["ok", "error"]
    data: SqlExecuteResponse | None = None
    error: ErrorBody | None = None
    cached: bool = False


class DashboardDataResponse(BaseModel):
    """Respuesta agregada de todos los widgets de un dashboard."""

    dashboard_id: UUID
    items: list[WidgetExecutionItem]
