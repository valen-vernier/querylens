"""Unidad de trabajo para transacciones explícitas del dominio."""

from __future__ import annotations

from types import TracebackType

from sqlalchemy.ext.asyncio import AsyncSession


class UnitOfWork:
    """Agrupa operaciones de repositorio en una única transacción."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def __aenter__(self) -> UnitOfWork:
        """Devuelve la unidad de trabajo al entrar al contexto."""
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """Deshace cambios ante errores y cierra la sesión."""
        if exc_type is not None:
            await self.rollback()
        await self.session.close()

    async def commit(self) -> None:
        """Confirma la transacción actual."""
        await self.session.commit()

    async def rollback(self) -> None:
        """Deshace la transacción actual."""
        await self.session.rollback()

    async def flush(self) -> None:
        """Sincroniza cambios con la base sin confirmar la transacción."""
        await self.session.flush()
