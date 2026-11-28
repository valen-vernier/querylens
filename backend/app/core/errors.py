"""Formato unificado de errores de la API."""

from __future__ import annotations

from enum import StrEnum

from fastapi import FastAPI, Request, status
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from starlette.exceptions import HTTPException as StarletteHTTPException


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


async def request_validation_error_handler(_request: Request, exc: Exception) -> JSONResponse:
    """Convierte errores de validación de FastAPI a la envoltura única."""
    if not isinstance(exc, RequestValidationError):
        raise exc
    payload = ErrorEnvelope(
        error=ErrorBody(
            code=ErrorCode.VALIDATION_ERROR,
            message="La solicitud contiene datos inválidos",
            details={"errors": jsonable_encoder(exc.errors())},
        )
    )
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content=payload.model_dump(mode="json"),
    )


async def http_exception_handler(_request: Request, exc: Exception) -> JSONResponse:
    """Convierte excepciones HTTP de Starlette a la envoltura única."""
    if not isinstance(exc, StarletteHTTPException):
        raise exc
    code = _http_error_code(exc.status_code)
    payload = ErrorEnvelope(
        error=ErrorBody(
            code=code,
            message=str(exc.detail),
            details={"path": _request.url.path},
        )
    )
    return JSONResponse(status_code=exc.status_code, content=payload.model_dump(mode="json"))


def _http_error_code(status_code: int) -> ErrorCode:
    """Mapea códigos HTTP a códigos de error estables."""
    mapping = {
        status.HTTP_401_UNAUTHORIZED: ErrorCode.AUTHENTICATION_ERROR,
        status.HTTP_403_FORBIDDEN: ErrorCode.AUTHORIZATION_ERROR,
        status.HTTP_404_NOT_FOUND: ErrorCode.NOT_FOUND,
        status.HTTP_409_CONFLICT: ErrorCode.CONFLICT,
        status.HTTP_429_TOO_MANY_REQUESTS: ErrorCode.RATE_LIMITED,
    }
    return mapping.get(status_code, ErrorCode.INTERNAL_ERROR)


def register_exception_handlers(app: FastAPI) -> None:
    """Registra los handlers de error sobre una aplicación FastAPI."""
    app.add_exception_handler(AppError, app_error_handler)
    app.add_exception_handler(RequestValidationError, request_validation_error_handler)
    app.add_exception_handler(StarletteHTTPException, http_exception_handler)
