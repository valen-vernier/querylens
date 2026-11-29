"""Pruebas de la caché TTL compartida por los dashboards."""

from __future__ import annotations

from app.core.cache import TTLCache


def test_cache_returns_value_before_expiration() -> None:
    """Un valor vigente se devuelve sin recalcularlo."""
    clock = [0.0]
    cache: TTLCache[str] = TTLCache(lambda: clock[0])

    cache.set("clave", "valor", 10)

    assert cache.get("clave") == "valor"


def test_cache_discards_expired_entries() -> None:
    """Un valor vencido se elimina y devuelve `None`."""
    clock = [0.0]
    cache: TTLCache[str] = TTLCache(lambda: clock[0])
    cache.set("clave", "valor", 5)

    clock[0] = 5.0

    assert cache.get("clave") is None
    assert cache.get("clave") is None


def test_cache_clear_removes_all_entries() -> None:
    """La caché puede vaciarse por completo."""
    cache: TTLCache[int] = TTLCache()
    cache.set("a", 1, 60)
    cache.set("b", 2, 60)

    cache.clear()

    assert cache.get("a") is None
    assert cache.get("b") is None
