"""Pruebas unitarias de la unidad de trabajo."""

from __future__ import annotations

from unittest.mock import AsyncMock

import pytest
from app.db.uow import UnitOfWork
from sqlalchemy.ext.asyncio import AsyncSession


async def test_commit_delegates_to_session() -> None:
    """La confirmación usa la sesión inyectada."""
    session = AsyncMock(spec=AsyncSession)
    uow = UnitOfWork(session)

    await uow.commit()

    session.commit.assert_awaited_once()


async def test_flush_and_rollback_delegate_to_session() -> None:
    """Flush y rollback usan la sesión inyectada."""
    session = AsyncMock(spec=AsyncSession)
    uow = UnitOfWork(session)

    await uow.flush()
    await uow.rollback()

    session.flush.assert_awaited_once()
    session.rollback.assert_awaited_once()


async def test_context_rolls_back_on_error_and_closes_session() -> None:
    """Una excepción dentro del contexto deshace y cierra."""
    session = AsyncMock(spec=AsyncSession)

    with pytest.raises(RuntimeError, match="boom"):
        async with UnitOfWork(session):
            raise RuntimeError("boom")

    session.rollback.assert_awaited_once()
    session.close.assert_awaited_once()


async def test_context_closes_session_on_success() -> None:
    """El contexto cierra la sesión aunque no haya errores."""
    session = AsyncMock(spec=AsyncSession)

    async with UnitOfWork(session):
        pass

    session.close.assert_awaited_once()
    session.rollback.assert_not_awaited()
