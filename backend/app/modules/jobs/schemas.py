"""Contratos de respuesta de los trabajos de consulta."""

from __future__ import annotations

from typing import Literal
from uuid import UUID

from pydantic import BaseModel


class AskJobAccepted(BaseModel):
    """Confirmación de encolado de una consulta en lenguaje natural."""

    job_id: UUID
    status: Literal["received"] = "received"
