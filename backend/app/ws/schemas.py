"""Contratos de mensajes del flujo WebSocket."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

from app.core.errors import ErrorBody
from app.modules.ask.schemas import AskResponse


class StatusMessage(BaseModel):
    """Cambio de estado del pipeline de consulta."""

    type: Literal["status"] = "status"
    status: str


class ResultMessage(BaseModel):
    """Resultado final de la consulta."""

    type: Literal["result"] = "result"
    data: AskResponse


class ErrorMessage(BaseModel):
    """Error unificado enviado por el canal."""

    type: Literal["error"] = "error"
    error: ErrorBody
