"""Pruebas unitarias de la migración de metadatos de Fase 7."""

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
    / "20261129a003_phase7_metadata.py"
)


@pytest.fixture
def migration_module() -> ModuleType:
    """Carga la migración sin ejecutar Alembic."""
    spec = importlib.util.spec_from_file_location("migration_phase7", MIGRATION_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError("No se pudo cargar la migración de Fase 7")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_revision_chain(migration_module: ModuleType) -> None:
    """La migración sigue a la del esquema demo."""
    assert migration_module.revision == "20261129a003"
    assert migration_module.down_revision == "20261128a002"


def test_upgrade_adds_columns_and_constraints(migration_module: ModuleType) -> None:
    """La migración añade los campos y restricciones de Fase 7."""
    fake_op = MagicMock()
    migration_module.op = fake_op

    migration_module.upgrade()

    assert fake_op.add_column.call_count == 8
    assert fake_op.create_check_constraint.call_count == 5


def test_downgrade_reverts_columns_and_constraints(migration_module: ModuleType) -> None:
    """La migración elimina todo lo añadido en orden inverso."""
    fake_op = MagicMock()
    migration_module.op = fake_op

    migration_module.downgrade()

    assert fake_op.drop_constraint.call_count == 5
    assert fake_op.drop_column.call_count == 8
