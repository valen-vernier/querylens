"""Construcción determinista del prompt de generación SQL."""

from __future__ import annotations

SYSTEM_PROMPT = (
    "Genera una única consulta SELECT para PostgreSQL sobre el esquema `demo`. "
    "Devuelve solo SQL, sin explicaciones, sin markdown y sin terminador de sentencia. "
    "No generes INSERT, UPDATE, DELETE, DDL, funciones de sistema ni acceso a otros esquemas."
)


def build_prompt(question: str, schema_hint: str) -> str:
    """Compone el system prompt con el esquema y la pregunta del usuario."""
    return f"{SYSTEM_PROMPT}\nEsquema disponible: {schema_hint}\nPregunta: {question}"
