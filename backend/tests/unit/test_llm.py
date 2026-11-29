"""Pruebas de los proveedores de lenguaje."""

from __future__ import annotations

import httpx
import pytest
from app.core.config import Settings
from app.core.errors import AppError
from app.core.llm import AnthropicProvider, MockProvider, get_llm_provider
from app.core.prompt_builder import build_prompt


class FakeResponse:
    """Respuesta HTTP simulada."""

    def __init__(self, payload: dict[str, object]) -> None:
        self.payload = payload

    def raise_for_status(self) -> None:
        """No lanza errores en la prueba."""

    def json(self) -> dict[str, object]:
        """Devuelve el cuerpo indicado."""
        return self.payload


class FakeClient:
    """Cliente HTTP simulado que registra la última petición."""

    def __init__(self, response: FakeResponse) -> None:
        self.response = response
        self.url = ""
        self.headers: dict[str, str] = {}
        self.payload: dict[str, object] = {}

    async def post(
        self,
        url: str,
        headers: dict[str, str],
        json: dict[str, object],
    ) -> FakeResponse:
        """Guarda los datos de la petición y devuelve la respuesta simulada."""
        self.url = url
        self.headers = headers
        self.payload = json
        return self.response


async def test_mock_provider_returns_valid_sql() -> None:
    """El proveedor mock devuelve una consulta determinista."""
    sql = await MockProvider().generate_sql("¿Cuántos registros hay?", "demo")

    assert sql == "SELECT 1 AS answer"


async def test_anthropic_provider_extracts_sql_from_text_blocks() -> None:
    """El proveedor Anthropic extrae SQL de bloques de texto."""
    response = FakeResponse(
        {"content": [{"type": "text", "text": "```sql\nSELECT 1 AS answer;\n```"}]}
    )
    client = FakeClient(response)
    provider = AnthropicProvider("test-key", "claude-sonnet-5-5", client)

    sql = await provider.generate_sql("dame un número", "demo")

    assert sql == "SELECT 1 AS answer"
    assert client.url == "/v1/messages"
    assert client.headers["x-api-key"] == "test-key"
    assert client.headers["anthropic-version"] == "2023-06-01"
    assert client.payload["system"] == build_prompt("dame un número", "demo")


async def test_anthropic_provider_rejects_invalid_payload() -> None:
    """Una respuesta sin bloques de texto se considera un error interno."""
    provider = AnthropicProvider(
        "test-key", "claude-sonnet-5-5", FakeClient(FakeResponse({"content": []}))
    )

    with pytest.raises(AppError):
        await provider.generate_sql("dame un número", "demo")


@pytest.mark.parametrize("provider_name", ["mock", "anthropic"])
def test_factory_selects_provider(provider_name: str) -> None:
    """La fábrica respeta la configuración del proveedor."""
    settings = Settings(
        _env_file=None,
        llm_provider=provider_name,
        anthropic_api_key="test-key",
    )

    provider = get_llm_provider(settings)

    assert isinstance(provider, MockProvider if provider_name == "mock" else AnthropicProvider)


def test_anthropic_factory_requires_api_key() -> None:
    """El proveedor Anthropic no se construye sin clave."""
    settings = Settings(_env_file=None, llm_provider="anthropic")

    with pytest.raises(AppError):
        get_llm_provider(settings)


async def test_http_errors_become_app_errors() -> None:
    """Los errores HTTP del proveedor se convierten en errores de dominio."""

    class ErrorClient(FakeClient):
        """Cliente que simula un fallo HTTP."""

        async def post(
            self,
            url: str,
            headers: dict[str, str],
            json: dict[str, object],
        ) -> FakeResponse:
            """Lanza un error de transporte."""
            raise httpx.ConnectError("sin conexión")

    provider = AnthropicProvider("test-key", "claude-sonnet-5-5", ErrorClient(FakeResponse({})))

    with pytest.raises(AppError):
        await provider.generate_sql("consulta", "demo")
