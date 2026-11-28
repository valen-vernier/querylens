"""Contratos de dashboards y widgets."""

from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

WidgetType = Literal["table", "bar", "line", "pie", "metric"]


class DashboardBase(BaseModel):
    """Datos editables de un dashboard."""

    title: str = Field(min_length=1, max_length=160)
    description: str | None = Field(default=None, max_length=500)
    layout: dict[str, object] = Field(default_factory=dict)


class DashboardCreate(DashboardBase):
    """Solicitud de creación de un dashboard."""


class DashboardUpdate(BaseModel):
    """Solicitud de actualización parcial de un dashboard."""

    title: str | None = Field(default=None, min_length=1, max_length=160)
    description: str | None = Field(default=None, max_length=500)
    layout: dict[str, object] | None = None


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
    position: int = Field(default=0, ge=0)


class WidgetCreate(WidgetBase):
    """Solicitud de creación de un widget."""


class WidgetUpdate(BaseModel):
    """Solicitud de actualización parcial de un widget."""

    title: str | None = Field(default=None, min_length=1, max_length=160)
    widget_type: WidgetType | None = None
    sql: str | None = Field(default=None, min_length=1, max_length=5000)
    config: dict[str, object] | None = None
    position: int | None = Field(default=None, ge=0)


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
