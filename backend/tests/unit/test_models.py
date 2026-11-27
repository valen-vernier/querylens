"""Pruebas unitarias del contrato de modelos del esquema `app`."""

from __future__ import annotations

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
from sqlalchemy.dialects.postgresql import JSONB
from sqlmodel import SQLModel

MODELS = (Role, User, UserRole, QueryHistory, SavedQuery, Dashboard, DashboardWidget, AuditLog)


def test_all_models_live_in_app_schema() -> None:
    """Ningún modelo interno debe caer en el esquema público."""
    for model in MODELS:
        assert model.__table__.schema == APP_SCHEMA


def test_metadata_contains_all_tables() -> None:
    """Alembic puede autogenerar desde un metadata completo."""
    table_names = set(SQLModel.metadata.tables)

    assert {f"{APP_SCHEMA}.{model.__tablename__}" for model in MODELS} <= table_names


def test_foreign_keys_reference_app_tables() -> None:
    """Las claves foráneas apuntan a tablas del esquema interno."""
    assert {fk.target_fullname for fk in UserRole.__table__.foreign_keys} == {
        "app.roles.id",
        "app.users.id",
    }
    assert next(iter(QueryHistory.__table__.foreign_keys)).target_fullname == "app.users.id"


def test_json_columns_use_jsonb() -> None:
    """Las columnas semi-estructuradas usan JSONB de PostgreSQL."""
    assert isinstance(Dashboard.__table__.c.layout.type, JSONB)
    assert isinstance(DashboardWidget.__table__.c.config.type, JSONB)
    assert isinstance(AuditLog.__table__.c.details.type, JSONB)


def test_status_constraints_are_named() -> None:
    """Los estados inválidos se rechazan en base de datos."""
    constraint_names = {constraint.name for constraint in QueryHistory.__table__.constraints}

    assert "ck_query_history_status" in constraint_names


def test_expected_indexes_exist() -> None:
    """Los índices compuestos declarados están presentes en el metadata."""
    index_names = {
        index.name for index in SQLModel.metadata.tables[f"{APP_SCHEMA}.query_history"].indexes
    }

    assert "ix_query_history_user_created" in index_names


def test_roles_relationship_is_many_to_many() -> None:
    """Un usuario puede tener varios roles y un rol varios usuarios."""
    assert User.roles.property.target.name == "roles"
    assert Role.users.property.target.name == "users"
