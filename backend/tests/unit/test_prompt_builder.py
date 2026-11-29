"""Pruebas del constructor de prompts NL→SQL."""

from __future__ import annotations

from app.core.prompt_builder import SYSTEM_PROMPT, build_prompt


def test_build_prompt_includes_schema_and_question() -> None:
    """El prompt incluye las reglas, el esquema y la pregunta del usuario."""
    prompt = build_prompt("ventas por estado", "tablas: orders, order_items")

    assert prompt.startswith(SYSTEM_PROMPT)
    assert "Esquema disponible: tablas: orders, order_items" in prompt
    assert "Pregunta: ventas por estado" in prompt
