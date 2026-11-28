"""Modelos del guardián de SQL."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ValidatedSQL:
    """Consulta validada, con límite aplicado y tablas referenciadas."""

    sql: str
    limit: int
    tables: tuple[str, ...]
