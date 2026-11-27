"""Formato unificado de errores de la API."""

from __future__ import annotations

from enum import StrEnum

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field


class ErrorCode(StrEnum):
    """Códigos estables devueltos en el cuerpo de error."""

    VALIDATION_ERROR = "validation_error"
    AUTHENTICATION_ERROR = "authentication_error"
    AUTHORIZATION_ERROR = "authorization_error"
    NOT_FOUND = "not_found"
    CONFLICT = "conflict"
    RATE_LIMITED = "rate_limited"
    INVALID_SQL = "invalid_sql"
    EXECUTION_ERROR = "execution_error"
    INTERNAL_ERROR = "internal_error"


class ErrorBody(BaseModel):
    """Detalle serializado de un error."""

    code: ErrorCode
    message: str
    details: dict[str, object] = Field(default_factory=dict)


class ErrorEnvelope(BaseModel):
    """Envoltorio común de todas las respuestas de error."""

    error: ErrorBody


class AppError(Exception):
    """Excepción de dominio traducible a respuesta HTTP."""

    def __init__(
        self,
        code: ErrorCode,
        message: str,
        status_code: int = status.HTTP_400_BAD_REQUEST,
        details: dict[str, object] | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.details = details or {}


async def app_error_handler(_request: Request, exc: Exception) -> JSONResponse:
    """Convierte una excepción de dominio en el formato unificado."""
    if not isinstance(exc, AppError):
        raise exc
    payload = ErrorEnvelope(
        error=ErrorBody(code=exc.code, message=exc.message, details=exc.details)
    )
    return JSONResponse(status_code=exc.status_code, content=payload.model_dump(mode="json"))


def register_exception_handlers(app: FastAPI) -> None:
    """Registra los handlers de error sobre una aplicación FastAPI."""
    app.add_exception_handler(AppError, app_error_handler)
