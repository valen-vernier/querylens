"""Configuración global de pruebas: event loop compatible con psycopg en Windows."""

from app.core.event_loop import use_selector_event_loop

use_selector_event_loop()
