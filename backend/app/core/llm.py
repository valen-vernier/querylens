"""Abstracción de proveedores de lenguaje para generar SQL."""

from __future__ import annotations

from typing import Protocol

import httpx

from app.core.config import Settings
from app.core.errors import AppError, ErrorCode

SYSTEM_PROMPT = (
    "Genera una única consulta SELECT para PostgreSQL sobre el esquema `demo`. "
    "Devuelve solo SQL, sin explicaciones, sin markdown y sin terminador de sentencia. "
    "No generes INSERT, UPDATE, DELETE, DDL, funciones de sistema ni acceso a otros esquemas."
)


class LLMProvider(Protocol):
    """Contrato mínimo que deben cumplir los proveedores de SQL."""

    async def generate_sql(self, question: str, schema_hint: str) -> str:
        """Devuelve una consulta SQL candidata para la pregunta indicada."""


class MockProvider:
    """Proveedor determinista para desarrollo y pruebas sin claves externas."""

    async def generate_sql(self, question: str, schema_hint: str) -> str:
        """Devuelve una consulta simple y válida sin depender de servicios externos."""
        del question, schema_hint
        return "SELECT 1 AS answer"


class AnthropicProvider:
    """Proveedor que usa la API Messages de Anthropic vía HTTP."""

    def __init__(
        self,
        api_key: str,
        model: str,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self.api_key = api_key
        self.model = model
        self.client = client or httpx.AsyncClient(
            base_url="https://api.anthropic.com", timeout=httpx.Timeout(30.0)
        )

    async def generate_sql(self, question: str, schema_hint: str) -> str:
        """Solicita SQL al modelo y extrae el texto de la respuesta."""
        payload: dict[str, object] = {
            "model": self.model,
            "max_tokens": 512,
            "system": f"{SYSTEM_PROMPT}\nEsquema disponible: {schema_hint}",
            "messages": [{"role": "user", "content": question}],
        }
        headers = {
            "x-api-key": self.api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }
        try:
            response = await self.client.post("/v1/messages", headers=headers, json=payload)
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise AppError(
                ErrorCode.INTERNAL_ERROR,
                "El proveedor de lenguaje no pudo generar SQL",
                status_code=502,
            ) from exc
        return _extract_sql(_response_text(response.json()))


def _response_text(payload: object) -> str:
    """Extrae los bloques de texto de una respuesta Messages."""
    if not isinstance(payload, dict):
        raise AppError(ErrorCode.INTERNAL_ERROR, "Respuesta inválida del proveedor de lenguaje")
    content = payload.get("content")
    if not isinstance(content, list):
        raise AppError(ErrorCode.INTERNAL_ERROR, "Respuesta inválida del proveedor de lenguaje")
    parts: list[str] = []
    for block in content:
        if isinstance(block, dict) and block.get("type") == "text":
            text = block.get("text")
            if isinstance(text, str):
                parts.append(text)
    if not parts:
        raise AppError(ErrorCode.INTERNAL_ERROR, "El proveedor no devolvió bloques de texto")
    return "".join(parts).strip()


def _extract_sql(text: str) -> str:
    """Quita bloques markdown y terminadores de sentencia de la respuesta."""
    value = text.strip()
    if value.startswith("```"):
        value = value.split("\n", 1)[1] if "\n" in value else ""
        value = value.split("```", 1)[0]
    return value.strip().rstrip(";").strip()


def get_llm_provider(settings: Settings) -> LLMProvider:
    """Construye el proveedor indicado por configuración."""
    if settings.llm_provider == "mock":
        return MockProvider()
    if settings.anthropic_api_key is None:
        raise AppError(
            ErrorCode.INTERNAL_ERROR,
            "ANTHROPIC_API_KEY es obligatoria para el proveedor anthropic",
        )
    return AnthropicProvider(
        api_key=settings.anthropic_api_key.get_secret_value(),
        model=settings.anthropic_model,
    )
