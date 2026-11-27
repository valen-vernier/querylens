"""Pruebas unitarias de la estructura de la migración inicial."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType
from unittest.mock import MagicMock

import pytest

MIGRATION_PATH = (
    Path(__file__).resolve().parents[2]
    / "migrations"
    / "versions"
    / "20261127a001_create_app_schema.py"
)


@pytest.fixture
def migration_module() -> ModuleType:
    """Carga la migración sin ejecutar Alembic."""
    spec = importlib.util.spec_from_file_location("migration_initial", MIGRATION_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError("No se pudo cargar la migración inicial")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_revision_identifiers(migration_module: ModuleType) -> None:
    """La migración inicial es la raíz de la historia."""
    assert migration_module.revision == "20261127a001"
    assert migration_module.down_revision is None


def test_upgrade_creates_schema_and_eight_tables(migration_module: ModuleType) -> None:
    """La migración crea el esquema y todas las tablas internas."""
    fake_op = MagicMock()
    migration_module.op = fake_op

    migration_module.upgrade()

    fake_op.execute.assert_called_once()
    assert fake_op.create_table.call_count == 8


def test_downgrade_drops_eight_tables(migration_module: ModuleType) -> None:
    """La migración revierte todas las tablas y el esquema."""
    fake_op = MagicMock()
    migration_module.op = fake_op

    migration_module.downgrade()

    assert fake_op.drop_table.call_count == 8
    fake_op.execute.assert_called_once()
