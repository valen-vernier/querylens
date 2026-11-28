"""Limitación de frecuencia en memoria para consultas."""

from __future__ import annotations

import asyncio
from collections import defaultdict, deque
from time import monotonic
from uuid import UUID

from fastapi import status

from app.core.errors import AppError, ErrorCode


class InMemoryRateLimiter:
    """Ventana deslizante por usuario, válida para una sola instancia."""

    def __init__(self, window_seconds: float = 60.0) -> None:
        self.window_seconds = window_seconds
        self._events: defaultdict[UUID, deque[float]] = defaultdict(deque)
        self._lock = asyncio.Lock()

    async def check(self, user_id: UUID, limit: int, now: float | None = None) -> None:
        """Registra una consulta o rechaza la que excede el límite."""
        current = monotonic() if now is None else now
        async with self._lock:
            events = self._events[user_id]
            while events and current - events[0] >= self.window_seconds:
                events.popleft()
            if len(events) >= limit:
                raise AppError(
                    ErrorCode.RATE_LIMITED,
                    "Demasiadas consultas en el último minuto",
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                )
            events.append(current)
