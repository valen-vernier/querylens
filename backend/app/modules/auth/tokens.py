"""Emisión y validación de tokens JWT."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Literal

import jwt
from pydantic import BaseModel

from app.core.config import Settings
from app.core.errors import AppError, ErrorCode
from app.modules.auth.schemas import StoredUser


class TokenPayload(BaseModel):
    """Datos verificados contenidos en un token."""

    sub: str
    type: Literal["access", "refresh"]
    roles: list[str]
    iat: int
    exp: int


def create_token(
    user: StoredUser,
    token_type: Literal["access", "refresh"],
    settings: Settings,
) -> str:
    """Firma un token JWT con expiración según su tipo."""
    now = datetime.now(UTC)
    ttl = (
        settings.access_token_ttl_seconds
        if token_type == "access"
        else settings.refresh_token_ttl_seconds
    )
    payload = {
        "sub": str(user.id),
        "type": token_type,
        "roles": list(user.roles),
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(seconds=ttl)).timestamp()),
    }
    return jwt.encode(payload, settings.jwt_secret_key.get_secret_value(), settings.jwt_algorithm)


def decode_token(
    token: str,
    settings: Settings,
    expected_type: Literal["access", "refresh"],
) -> TokenPayload:
    """Valida la firma, expiración y tipo de un token."""
    try:
        raw = jwt.decode(
            token,
            settings.jwt_secret_key.get_secret_value(),
            algorithms=[settings.jwt_algorithm],
        )
    except jwt.PyJWTError as exc:
        raise AppError(
            ErrorCode.AUTHENTICATION_ERROR,
            "Token inválido o expirado",
            status_code=401,
        ) from exc
    payload = TokenPayload.model_validate(raw)
    if payload.type != expected_type:
        raise AppError(
            ErrorCode.AUTHENTICATION_ERROR,
            "Tipo de token inesperado",
            status_code=401,
        )
    return payload
