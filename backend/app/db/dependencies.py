"""Dependencias compartidas de la capa de datos."""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_session
from app.db.uow import UnitOfWork

SessionDep = Annotated[AsyncSession, Depends(get_session)]


def get_uow(session: SessionDep) -> UnitOfWork:
    """Entrega una unidad de trabajo ligada a la sesión del request."""
    return UnitOfWork(session)


UowDep = Annotated[UnitOfWork, Depends(get_uow)]
