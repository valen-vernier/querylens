"""Motor asíncrono y proveedor de sesiones de SQLAlchemy."""

from __future__ import annotations

from collections.abc import AsyncIterator

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import Settings, get_settings


def create_engine(settings: Settings | None = None) -> AsyncEngine:
    """Construye el engine asíncrono usando la configuración indicada."""
    effective = settings or get_settings()
    return create_async_engine(effective.database_url, pool_pre_ping=True)


engine = create_engine()
SessionFactory = async_sessionmaker(bind=engine, expire_on_commit=False, autoflush=False)


async def get_session() -> AsyncIterator[AsyncSession]:
    """Entrega una sesión por request y garantiza su cierre."""
    async with SessionFactory() as session:
        yield session


async def dispose_engine() -> None:
    """Cierra el pool al finalizar el proceso o una prueba."""
    await engine.dispose()
