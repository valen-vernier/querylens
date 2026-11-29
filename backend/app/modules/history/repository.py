"""Persistencia del historial y las consultas guardadas."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import col, func, or_, select

from app.db.models import QueryHistory, SavedQuery
from app.modules.history.schemas import SavedQueryCreate, SavedQueryUpdate


class HistoryRepository:
    """Operaciones de persistencia del módulo de historial."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def list_history(
        self, user_id: UUID, limit: int, offset: int
    ) -> tuple[list[QueryHistory], int]:
        """Devuelve una página del historial del usuario y el total."""
        condition = col(QueryHistory.user_id) == user_id
        rows = await self.session.execute(
            select(QueryHistory)
            .where(condition)
            .order_by(col(QueryHistory.created_at).desc())
            .limit(limit)
            .offset(offset)
        )
        total = await self.session.execute(
            select(func.count()).select_from(QueryHistory).where(condition)
        )
        return list(rows.scalars().all()), int(total.scalar_one())

    async def get_history(self, user_id: UUID, history_id: UUID) -> QueryHistory | None:
        """Busca un registro de historial propiedad del usuario."""
        result = await self.session.execute(
            select(QueryHistory).where(
                col(QueryHistory.id) == history_id,
                col(QueryHistory.user_id) == user_id,
            )
        )
        return result.scalars().one_or_none()

    async def list_saved(
        self, user_id: UUID, limit: int, offset: int
    ) -> tuple[list[SavedQuery], int]:
        """Devuelve consultas propias y compartidas, paginadas."""
        condition = or_(
            col(SavedQuery.user_id) == user_id,
            col(SavedQuery.visibility) == "shared",
        )
        rows = await self.session.execute(
            select(SavedQuery)
            .where(condition)
            .order_by(col(SavedQuery.updated_at).desc())
            .limit(limit)
            .offset(offset)
        )
        total = await self.session.execute(
            select(func.count()).select_from(SavedQuery).where(condition)
        )
        return list(rows.scalars().all()), int(total.scalar_one())

    async def get_saved(self, user_id: UUID, saved_id: UUID) -> SavedQuery | None:
        """Busca una consulta propia o compartida accesible por el usuario."""
        result = await self.session.execute(
            select(SavedQuery).where(
                col(SavedQuery.id) == saved_id,
                or_(
                    col(SavedQuery.user_id) == user_id,
                    col(SavedQuery.visibility) == "shared",
                ),
            )
        )
        return result.scalars().one_or_none()

    async def get_saved_by_name(self, user_id: UUID, name: str) -> SavedQuery | None:
        """Busca una consulta guardada por nombre dentro del usuario."""
        result = await self.session.execute(
            select(SavedQuery).where(
                col(SavedQuery.user_id) == user_id,
                col(SavedQuery.name) == name,
            )
        )
        return result.scalars().one_or_none()

    async def create_saved(self, user_id: UUID, request: SavedQueryCreate) -> SavedQuery:
        """Crea una consulta guardada sin hacer commit."""
        saved = SavedQuery(
            user_id=user_id,
            name=request.name,
            sql=request.sql,
            description=request.description,
            question=request.question,
            tags=request.tags,
            visibility=request.visibility,
        )
        self.session.add(saved)
        return saved

    def update_saved(self, saved: SavedQuery, request: SavedQueryUpdate) -> None:
        """Aplica una actualización parcial a la consulta guardada."""
        if request.name is not None:
            saved.name = request.name
        if request.sql is not None:
            saved.sql = request.sql
        if request.description is not None:
            saved.description = request.description
        if request.question is not None:
            saved.question = request.question
        if request.tags is not None:
            saved.tags = request.tags
        if request.visibility is not None:
            saved.visibility = request.visibility

    async def delete_saved(self, saved: SavedQuery) -> None:
        """Elimina la consulta guardada sin hacer commit."""
        await self.session.delete(saved)
