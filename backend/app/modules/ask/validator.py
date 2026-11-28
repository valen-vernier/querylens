"""Compatibilidad del validador ubicado ahora en `app.modules.sql_guard`."""

from __future__ import annotations

from app.modules.sql_guard.schemas import ValidatedSQL
from app.modules.sql_guard.validator import validate_sql

__all__ = ["ValidatedSQL", "validate_sql"]
