"""Configuración del event loop requerida por psycopg en Windows."""

from __future__ import annotations

import asyncio
import sys


def use_selector_event_loop() -> None:
    """Fuerza `SelectorEventLoop` en Windows antes de crear el loop."""
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
