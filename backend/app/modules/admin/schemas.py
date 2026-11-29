"""Contratos de salida de las métricas administrativas."""

from __future__ import annotations

from pydantic import BaseModel, Field


class AdminMetrics(BaseModel):
    """Indicadores agregados del esquema interno."""

    users: int = Field(ge=0)
    active_users: int = Field(ge=0)
    query_history: int = Field(ge=0)
    failed_queries: int = Field(ge=0)
    saved_queries: int = Field(ge=0)
    shared_queries: int = Field(ge=0)
    dashboards: int = Field(ge=0)
    widgets: int = Field(ge=0)
    audit_events: int = Field(ge=0)
