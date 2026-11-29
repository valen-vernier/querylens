"""Registro en memoria de trabajos y sus eventos de progreso."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from typing import cast
from uuid import UUID, uuid4

from app.core.errors import AppError, ErrorBody, ErrorCode
from app.modules.ask.schemas import AskResponse
from app.ws.schemas import ErrorMessage, ResultMessage, StatusMessage

WsMessage = StatusMessage | ResultMessage | ErrorMessage
SerializedMessage = dict[str, object]


@dataclass
class _Job:
    """Estado interno de un trabajo de consulta."""

    job_id: UUID
    events: list[SerializedMessage] = field(default_factory=list)
    subscribers: set[asyncio.Queue[SerializedMessage]] = field(default_factory=set)

    @property
    def last_status(self) -> str | None:
        """Devuelve el último estado publicado, si lo hay."""
        for event in reversed(self.events):
            status = event.get("status")
            if event.get("type") == "status" and isinstance(status, str):
                return status
        return None


class JobStore:
    """Almacena trabajos efímeros y reparte sus eventos a los suscriptores."""

    def __init__(self) -> None:
        self._jobs: dict[UUID, _Job] = {}

    def create(self) -> UUID:
        """Crea un trabajo y publica el evento inicial `received`."""
        job_id = uuid4()
        self._jobs[job_id] = _Job(job_id)
        self._publish(job_id, StatusMessage(status="received"))
        return job_id

    async def status(self, job_id: UUID, status: str) -> None:
        """Publica un cambio de estado del pipeline."""
        self._publish(job_id, StatusMessage(status=status))

    async def complete(self, job_id: UUID, result: AskResponse) -> None:
        """Publica el estado final `done` y el resultado de la consulta."""
        self._publish(job_id, StatusMessage(status="done"))
        self._publish(job_id, ResultMessage(data=result))

    async def fail(self, job_id: UUID, error: ErrorBody) -> None:
        """Publica el estado de error, si falta, y la envoltura de error."""
        job = self._get(job_id)
        if job.last_status != "error":
            self._publish(job_id, StatusMessage(status="error"))
        self._publish(job_id, ErrorMessage(error=error))

    def statuses(self, job_id: UUID) -> list[str]:
        """Devuelve la secuencia de estados publicados por un trabajo."""
        statuses: list[str] = []
        for event in self._get(job_id).events:
            status = event.get("status")
            if event.get("type") == "status" and isinstance(status, str):
                statuses.append(status)
        return statuses

    async def stream(self, job_id: UUID) -> AsyncIterator[SerializedMessage]:
        """Reproduce los eventos existentes y espera los futuros hasta un evento terminal."""
        job = self._get(job_id)
        queue: asyncio.Queue[SerializedMessage] = asyncio.Queue()
        for event in job.events:
            queue.put_nowait(event)
        job.subscribers.add(queue)
        try:
            while True:
                message = await queue.get()
                yield message
                if message.get("type") in {"result", "error"}:
                    return
        finally:
            job.subscribers.discard(queue)

    def clear(self) -> None:
        """Elimina todos los trabajos; útil para aislar pruebas."""
        self._jobs.clear()

    def _publish(self, job_id: UUID, message: WsMessage) -> None:
        """Añade un mensaje al historial y lo entrega a los suscriptores actuales."""
        job = self._get(job_id)
        serialized = cast(SerializedMessage, message.model_dump(mode="json"))
        job.events.append(serialized)
        for queue in tuple(job.subscribers):
            queue.put_nowait(serialized)

    def _get(self, job_id: UUID) -> _Job:
        """Resuelve un trabajo o lanza un error de dominio unificado."""
        job = self._jobs.get(job_id)
        if job is None:
            raise AppError(
                ErrorCode.NOT_FOUND,
                "El trabajo de consulta no existe",
                details={"job_id": str(job_id)},
            )
        return job


job_store = JobStore()
