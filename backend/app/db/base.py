"""Exporta los modelos para que Alembic detecte el metadata completo."""

from sqlmodel import SQLModel

from app.db.models import (
    APP_SCHEMA,
    AuditLog,
    Dashboard,
    DashboardWidget,
    QueryHistory,
    Role,
    SavedQuery,
    User,
    UserRole,
)

metadata = SQLModel.metadata

__all__ = [
    "APP_SCHEMA",
    "AuditLog",
    "Dashboard",
    "DashboardWidget",
    "QueryHistory",
    "Role",
    "SavedQuery",
    "User",
    "UserRole",
    "metadata",
]
