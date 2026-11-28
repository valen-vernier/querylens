"""Persistencia de historial y auditoría de consultas."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import AuditLog, QueryHistory


class AskRepository:
    """Operaciones de persistencia del flujo de consulta."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create_history(self, user_id: UUID, question: str) -> QueryHistory:
        """Crea un registro de consulta en estado pendiente."""
        history = QueryHistory(user_id=user_id, question=question, status="pending")
        self.session.add(history)
        return history

    def update_history(
        self,
        history: QueryHistory,
        *,
        status: str,
        generated_sql: str | None = None,
        duration_ms: int | None = None,
        error_message: str | None = None,
        finished_at: datetime | None = None,
    ) -> None:
        """Actualiza el estado y el resultado de una consulta."""
        history.status = status
        if generated_sql is not None:
            history.generated_sql = generated_sql
        if duration_ms is not None:
            history.duration_ms = duration_ms
        if error_message is not None:
            history.error_message = error_message
        if finished_at is not None:
            history.finished_at = finished_at

    async def add_audit(
        self,
        *,
        user_id: UUID,
        resource_id: str,
        action: str,
        success: bool,
        details: dict[str, object],
    ) -> None:
        """Registra un evento de auditoría sin hacer commit."""
        entry = AuditLog(
            user_id=user_id,
            action=action,
            resource_type="query",
            resource_id=resource_id,
            success=success,
            details=details,
        )
        self.session.add(entry)
