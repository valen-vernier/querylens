"""Casos de uso del historial y las consultas guardadas."""

from __future__ import annotations

from typing import NoReturn
from uuid import UUID

from fastapi import status

from app.core.config import Settings
from app.core.errors import AppError, ErrorCode
from app.db.uow import UnitOfWork
from app.modules.ask.repository import AskRepository
from app.modules.execution.executor import QueryExecutor
from app.modules.history.repository import HistoryRepository
from app.modules.history.schemas import (
    HistoryList,
    HistoryRead,
    SavedQueryCreate,
    SavedQueryList,
    SavedQueryRead,
    SavedQueryUpdate,
)
from app.modules.sql.schemas import SqlExecuteResponse
from app.modules.sql_guard.validator import validate_sql


class HistoryService:
    """Gestiona el historial personal y las consultas guardadas."""

    def __init__(
        self, uow: UnitOfWork, settings: Settings, executor: QueryExecutor | None = None
    ) -> None:
        self.uow = uow
        self.settings = settings
        self.repository = HistoryRepository(uow.session)
        self.audit_repository = AskRepository(uow.session)
        self.executor = executor or QueryExecutor()

    async def list_history(self, user_id: UUID, limit: int, offset: int) -> HistoryList:
        """Devuelve el historial paginado del usuario."""
        rows, total = await self.repository.list_history(user_id, limit, offset)
        return HistoryList(items=[HistoryRead.model_validate(row) for row in rows], total=total)

    async def get_history(self, user_id: UUID, history_id: UUID) -> HistoryRead:
        """Devuelve un registro del historial por identificador."""
        row = await self.repository.get_history(user_id, history_id)
        if row is None:
            self._not_found("historial")
        return HistoryRead.model_validate(row)

    async def list_saved(self, user_id: UUID, limit: int, offset: int) -> SavedQueryList:
        """Devuelve las consultas guardadas paginadas del usuario."""
        rows, total = await self.repository.list_saved(user_id, limit, offset)
        return SavedQueryList(
            items=[SavedQueryRead.model_validate(row) for row in rows], total=total
        )

    async def create_saved(self, user_id: UUID, request: SavedQueryCreate) -> SavedQueryRead:
        """Valida la SQL y guarda una consulta con nombre único por usuario."""
        validate_sql(request.sql, self.settings)
        if await self.repository.get_saved_by_name(user_id, request.name) is not None:
            raise AppError(
                ErrorCode.CONFLICT,
                "Ya existe una consulta guardada con ese nombre",
                status_code=status.HTTP_409_CONFLICT,
            )
        saved = await self.repository.create_saved(user_id, request)
        await self.audit_repository.add_audit(
            user_id=user_id,
            resource_id=str(saved.id),
            action="save_query",
            success=True,
            details={
                "name": request.name,
                "question": request.question,
                "tags": request.tags,
                "visibility": request.visibility,
            },
        )
        await self.uow.commit()
        return SavedQueryRead.model_validate(saved)

    async def get_saved(self, user_id: UUID, saved_id: UUID) -> SavedQueryRead:
        """Devuelve una consulta guardada por identificador."""
        saved = await self.repository.get_saved(user_id, saved_id)
        if saved is None:
            self._not_found("consulta guardada")
        return SavedQueryRead.model_validate(saved)

    async def update_saved(
        self, user_id: UUID, saved_id: UUID, request: SavedQueryUpdate
    ) -> SavedQueryRead:
        """Actualiza una consulta guardada validando la nueva SQL."""
        saved = await self.repository.get_saved(user_id, saved_id)
        if saved is None or saved.user_id != user_id:
            self._not_found("consulta guardada")
        if request.sql is not None:
            validate_sql(request.sql, self.settings)
        if request.name is not None:
            duplicate = await self.repository.get_saved_by_name(user_id, request.name)
            if duplicate is not None and duplicate.id != saved.id:
                raise AppError(
                    ErrorCode.CONFLICT,
                    "Ya existe una consulta guardada con ese nombre",
                    status_code=status.HTTP_409_CONFLICT,
                )
        self.repository.update_saved(saved, request)
        await self.audit_repository.add_audit(
            user_id=user_id,
            resource_id=str(saved.id),
            action="update_query",
            success=True,
            details={"name": saved.name, "visibility": saved.visibility},
        )
        await self.uow.commit()
        return SavedQueryRead.model_validate(saved)

    async def delete_saved(self, user_id: UUID, saved_id: UUID) -> None:
        """Elimina una consulta guardada propiedad del usuario."""
        saved = await self.repository.get_saved(user_id, saved_id)
        if saved is None or saved.user_id != user_id:
            self._not_found("consulta guardada")
        await self.audit_repository.add_audit(
            user_id=user_id,
            resource_id=str(saved.id),
            action="delete_query",
            success=True,
            details={"name": saved.name},
        )
        await self.repository.delete_saved(saved)
        await self.uow.commit()

    async def execute_saved(
        self, user_id: UUID, saved_id: UUID, limit: int | None, explain: bool
    ) -> SqlExecuteResponse:
        """Ejecuta una consulta guardada con el guardián y el executor seguros."""
        saved = await self.repository.get_saved(user_id, saved_id)
        if saved is None:
            self._not_found("consulta guardada")
        validated = validate_sql(saved.sql, self.settings, limit)
        result = await self.executor.execute(validated.sql, self.settings, explain)
        await self.audit_repository.add_audit(
            user_id=user_id,
            resource_id=str(saved.id),
            action="execute_saved_query",
            success=True,
            details={
                "name": saved.name,
                "visibility": saved.visibility,
                "tables": list(validated.tables),
            },
        )
        await self.uow.commit()
        return SqlExecuteResponse(sql=validated.sql, **result.model_dump())

    def _not_found(self, resource: str) -> NoReturn:
        """Lanza un error 404 para un recurso no propiedad del usuario."""
        raise AppError(
            ErrorCode.NOT_FOUND,
            f"No se encontró la {resource} solicitada",
            status_code=status.HTTP_404_NOT_FOUND,
        )
