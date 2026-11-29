"""Caché en memoria con expiración por tiempo."""

from __future__ import annotations

from collections.abc import Callable
from time import monotonic


class TTLCache[T]:
    """Guarda valores por clave durante un número determinado de segundos."""

    def __init__(self, clock: Callable[[], float] = monotonic) -> None:
        self._clock = clock
        self._entries: dict[str, tuple[float, T]] = {}

    def get(self, key: str) -> T | None:
        """Devuelve el valor vigente de una clave o `None` si expiró."""
        entry = self._entries.get(key)
        if entry is None:
            return None
        expires_at, value = entry
        if self._clock() >= expires_at:
            del self._entries[key]
            return None
        return value

    def set(self, key: str, value: T, ttl_seconds: float) -> None:
        """Almacena un valor con una vida útil expresada en segundos."""
        self._entries[key] = (self._clock() + ttl_seconds, value)

    def clear(self) -> None:
        """Elimina todas las entradas de la caché."""
        self._entries.clear()
