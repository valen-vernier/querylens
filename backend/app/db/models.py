"""Modelos persistentes del esquema interno `app`."""

from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlmodel import Field, Relationship, SQLModel

APP_SCHEMA = "app"

SQLModel.metadata.naming_convention = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


def utcnow() -> datetime:
    """Devuelve la hora UTC actual con zona horaria."""
    return datetime.now(UTC)


class UserRole(SQLModel, table=True):
    """Tabla de unión entre usuarios y roles."""

    __tablename__ = "user_roles"
    __table_args__ = {"schema": APP_SCHEMA}

    user_id: UUID = Field(foreign_key="app.users.id", primary_key=True)
    role_id: int = Field(foreign_key="app.roles.id", primary_key=True)


class Role(SQLModel, table=True):
    """Rol RBAC asignable a uno o más usuarios."""

    __tablename__ = "roles"
    __table_args__ = {"schema": APP_SCHEMA}

    id: int | None = Field(default=None, primary_key=True)
    name: str = Field(max_length=20, unique=True, index=True)

    users: list["User"] = Relationship(back_populates="roles", link_model=UserRole)


class User(SQLModel, table=True):
    """Usuario autenticable de la plataforma."""

    __tablename__ = "users"
    __table_args__ = {"schema": APP_SCHEMA}

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    email: str = Field(max_length=320, unique=True, index=True)
    hashed_password: str = Field(max_length=255)
    is_active: bool = Field(default=True)
    created_at: datetime = Field(
        default_factory=utcnow,
        sa_column=Column(DateTime(timezone=True), nullable=False, server_default=func.now()),
    )
    updated_at: datetime = Field(
        default_factory=utcnow,
        sa_column=Column(
            DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
        ),
    )

    roles: list[Role] = Relationship(back_populates="users", link_model=UserRole)


class QueryHistory(SQLModel, table=True):
    """Registro de una consulta en lenguaje natural y su resultado."""

    __tablename__ = "query_history"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'generating_sql', 'validating', 'executing', 'done', 'error')",
            name="status",
        ),
        Index("ix_query_history_user_created", "user_id", "created_at"),
        {"schema": APP_SCHEMA},
    )

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    user_id: UUID = Field(foreign_key="app.users.id", index=True)
    question: str = Field(max_length=1000)
    generated_sql: str | None = Field(default=None, sa_column=Column(Text, nullable=True))
    status: str = Field(max_length=20, default="pending")
    duration_ms: int | None = Field(default=None)
    error_message: str | None = Field(default=None, sa_column=Column(Text, nullable=True))
    created_at: datetime = Field(
        default_factory=utcnow,
        sa_column=Column(DateTime(timezone=True), nullable=False, server_default=func.now()),
    )
    finished_at: datetime | None = Field(
        default=None, sa_column=Column(DateTime(timezone=True), nullable=True)
    )


class SavedQuery(SQLModel, table=True):
    """Consulta SQL guardada por un usuario."""

    __tablename__ = "saved_queries"
    __table_args__ = (
        UniqueConstraint("user_id", "name", name="user_id_name"),
        CheckConstraint("visibility IN ('private', 'shared')", name="visibility"),
        Index("ix_saved_queries_user_updated", "user_id", "updated_at"),
        {"schema": APP_SCHEMA},
    )

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    user_id: UUID = Field(foreign_key="app.users.id")
    name: str = Field(max_length=120)
    sql: str = Field(sa_column=Column(Text, nullable=False))
    description: str | None = Field(default=None, max_length=500)
    question: str | None = Field(default=None, max_length=1000)
    tags: list[str] = Field(
        default_factory=list,
        sa_column=Column(JSONB, nullable=False, server_default="[]"),
    )
    visibility: str = Field(default="private", max_length=12)
    created_at: datetime = Field(
        default_factory=utcnow,
        sa_column=Column(DateTime(timezone=True), nullable=False, server_default=func.now()),
    )
    updated_at: datetime = Field(
        default_factory=utcnow,
        sa_column=Column(
            DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
        ),
    )


class Dashboard(SQLModel, table=True):
    """Panel con widgets configurables."""

    __tablename__ = "dashboards"
    __table_args__ = (
        CheckConstraint("grid_columns BETWEEN 1 AND 24", name="grid_columns"),
        CheckConstraint("row_height BETWEEN 20 AND 400", name="row_height"),
        Index("ix_dashboards_owner_title", "owner_id", "title"),
        {"schema": APP_SCHEMA},
    )

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    owner_id: UUID = Field(foreign_key="app.users.id")
    title: str = Field(max_length=160)
    description: str | None = Field(default=None, max_length=500)
    layout: dict[str, object] = Field(
        default_factory=dict,
        sa_column=Column(JSONB, nullable=False, server_default="{}"),
    )
    grid_columns: int = Field(default=12)
    row_height: int = Field(default=80)
    created_at: datetime = Field(
        default_factory=utcnow,
        sa_column=Column(DateTime(timezone=True), nullable=False, server_default=func.now()),
    )
    updated_at: datetime = Field(
        default_factory=utcnow,
        sa_column=Column(
            DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
        ),
    )


class DashboardWidget(SQLModel, table=True):
    """Widget perteneciente a un dashboard."""

    __tablename__ = "dashboard_widgets"
    __table_args__ = (
        CheckConstraint(
            "widget_type IN ('table', 'bar', 'line', 'pie', 'metric')", name="widget_type"
        ),
        CheckConstraint("width BETWEEN 1 AND 12", name="width"),
        CheckConstraint("height BETWEEN 1 AND 6", name="height"),
        Index("ix_dashboard_widgets_dashboard_position", "dashboard_id", "position"),
        {"schema": APP_SCHEMA},
    )

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    dashboard_id: UUID = Field(
        sa_column=Column(
            PGUUID(as_uuid=True),
            ForeignKey("app.dashboards.id", ondelete="CASCADE"),
            nullable=False,
        )
    )
    title: str = Field(max_length=160)
    widget_type: str = Field(max_length=20)
    sql: str = Field(sa_column=Column(Text, nullable=False))
    config: dict[str, object] = Field(
        default_factory=dict,
        sa_column=Column(JSONB, nullable=False, server_default="{}"),
    )
    axes: dict[str, object] = Field(
        default_factory=dict,
        sa_column=Column(JSONB, nullable=False, server_default="{}"),
    )
    position: int = Field(default=0, ge=0)
    width: int = Field(default=6)
    height: int = Field(default=4)
    created_at: datetime = Field(
        default_factory=utcnow,
        sa_column=Column(DateTime(timezone=True), nullable=False, server_default=func.now()),
    )


class AuditLog(SQLModel, table=True):
    """Evento de auditoría de acciones sensibles."""

    __tablename__ = "audit_log"
    __table_args__ = (
        Index("ix_audit_log_user_created", "user_id", "created_at"),
        Index("ix_audit_log_action_created", "action", "created_at"),
        {"schema": APP_SCHEMA},
    )

    id: int | None = Field(
        default=None,
        sa_column=Column(BigInteger, Identity(), primary_key=True),
    )
    user_id: UUID | None = Field(
        default=None,
        sa_column=Column(
            PGUUID(as_uuid=True),
            ForeignKey("app.users.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    action: str = Field(max_length=80)
    resource_type: str = Field(max_length=80)
    resource_id: str | None = Field(default=None, max_length=120)
    ip_address: str | None = Field(default=None, max_length=45)
    user_agent: str | None = Field(default=None, max_length=500)
    success: bool = Field(default=True)
    details: dict[str, object] = Field(
        default_factory=dict,
        sa_column=Column(JSONB, nullable=False, server_default="{}"),
    )
    created_at: datetime = Field(
        default_factory=utcnow,
        sa_column=Column(DateTime(timezone=True), nullable=False, server_default=func.now()),
    )
