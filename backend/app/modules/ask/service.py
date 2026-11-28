"""Orquestación del flujo lenguaje natural a SQL ejecutado."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from time import perf_counter
from uuid import UUID

from fastapi import status

from app.core.config import Settings
from app.core.errors import AppError, ErrorCode
from app.core.llm import LLMProvider
from app.db.models import utcnow
from app.db.uow import UnitOfWork
from app.modules.ask.executor import QueryExecutor
from app.modules.ask.rate_limit import InMemoryRateLimiter
from app.modules.ask.repository import AskRepository
from app.modules.ask.schemas import AskRequest, AskResponse
from app.modules.ask.validator import validate_sql

rate_limiter = InMemoryRateLimiter()
ProgressCallback = Callable[[str], Awaitable[None]]


class AskService:
    """Genera, valida, ejecuta y registra una consulta."""

    def __init__(
        self,
        uow: UnitOfWork,
        settings: Settings,
        llm: LLMProvider,
        executor: QueryExecutor | None = None,
        limiter: InMemoryRateLimiter | None = None,
    ) -> None:
        self.uow = uow
        self.settings = settings
        self.llm = llm
        self.executor = executor or QueryExecutor()
        self.limiter = limiter or rate_limiter
        self.repository = AskRepository(uow.session)

    async def ask(
        self, user_id: UUID, request: AskRequest, progress: ProgressCallback | None = None
    ) -> AskResponse:
        """Ejecuta el pipeline completo y persiste el resultado."""
        await self.limiter.check(user_id, self.settings.ask_rate_limit_per_minute)
        started = perf_counter()
        history = await self.repository.create_history(user_id, request.question)
        await self.uow.flush()

        try:
            self.repository.update_history(history, status="generating_sql")
            await self._notify(progress, "generating_sql")
            raw_sql = await self.llm.generate_sql(
                request.question, f"Esquema consultable: {self.settings.demo_schema}"
            )
            validated = validate_sql(raw_sql, self.settings, request.limit)
            self.repository.update_history(
                history, status="validating", generated_sql=validated.sql
            )
            await self._notify(progress, "validating")
            await self._notify(progress, "executing")
            result = await self.executor.execute(validated.sql, self.settings)
            duration_ms = self._duration_ms(started)
            self.repository.update_history(
                history,
                status="done",
                duration_ms=duration_ms,
                finished_at=utcnow(),
            )
            await self._notify(progress, "done")
            await self.repository.add_audit(
                user_id=user_id,
                resource_id=str(history.id),
                action="ask",
                success=True,
                details={"question": request.question, "tables": list(validated.tables)},
            )
            await self.uow.commit()
            return AskResponse(
                id=history.id,
                question=request.question,
                generated_sql=validated.sql,
                limit=validated.limit,
                columns=list(result.columns),
                rows=[dict(row) for row in result.rows],
                row_count=len(result.rows),
                duration_ms=duration_ms,
                chart=result.chart,
            )
        except Exception as exc:
            error = self._to_app_error(exc)
            await self._notify(progress, "error")
            self.repository.update_history(
                history,
                status="error",
                duration_ms=self._duration_ms(started),
                error_message=error.message,
                finished_at=utcnow(),
            )
            await self.repository.add_audit(
                user_id=user_id,
                resource_id=str(history.id),
                action="ask",
                success=False,
                details={"code": error.code.value, "reason": error.message},
            )
            await self.uow.commit()
            raise error from exc

    def _duration_ms(self, started: float) -> int:
        """Devuelve los milisegundos transcurridos desde el inicio."""
        return max(0, int((perf_counter() - started) * 1000))

    async def _notify(self, progress: ProgressCallback | None, status: str) -> None:
        """Publica un cambio de estado cuando hay un canal de progreso."""
        if progress is not None:
            await progress(status)

    def _to_app_error(self, exc: Exception) -> AppError:
        """Normaliza errores de dominio y errores inesperados."""
        if isinstance(exc, AppError):
            return exc
        return AppError(
            ErrorCode.EXECUTION_ERROR,
            "No se pudo ejecutar la consulta",
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            details={"reason": type(exc).__name__},
        )
