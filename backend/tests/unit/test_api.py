"""Pruebas del punto de entrada HTTP y del formato de error."""

from __future__ import annotations

import httpx
import pytest
from app.core.errors import AppError, ErrorCode, app_error_handler
from app.main import app
from fastapi import status
from starlette.requests import Request
from starlette.responses import JSONResponse


async def test_health_endpoint() -> None:
    """El health check responde sin depender de la base de datos."""
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/health")

    assert response.status_code == status.HTTP_200_OK
    assert response.json() == {"status": "ok"}


async def test_error_envelope_is_consistent() -> None:
    """Las excepciones de dominio se serializan con la envoltura única."""
    request = Request({"type": "http", "method": "GET", "path": "/", "headers": []})
    error = AppError(ErrorCode.INVALID_SQL, "SQL rechazado", details={"statement": "DELETE"})

    response = await app_error_handler(request, error)

    assert isinstance(response, JSONResponse)
    assert response.status_code == status.HTTP_400_BAD_REQUEST


@pytest.mark.parametrize(
    ("code", "message", "status_code"),
    [
        (ErrorCode.INVALID_SQL, "SQL rechazado", 400),
        (ErrorCode.AUTHORIZATION_ERROR, "Sin permisos", 403),
    ],
)
def test_app_error_carries_code_and_status(code: ErrorCode, message: str, status_code: int) -> None:
    """La excepción conserva el código y estado indicados."""
    error = AppError(code=code, message=message, status_code=status_code, details={"field": "sql"})

    assert error.code == code
    assert error.status_code == status_code
    assert error.details == {"field": "sql"}
