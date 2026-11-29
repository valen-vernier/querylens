"""Rutas HTTP del flujo asíncrono de consulta en lenguaje natural."""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, status

from app.core.config import Settings, get_settings
from app.core.errors import AppError, ErrorBody, ErrorCode
from app.core.llm import get_llm_provider
from app.db.models import User
from app.db.session import SessionFactory
from app.db.uow import UnitOfWork
from app.modules.ask.schemas import AskRequest
from app.modules.ask.service import AskService
from app.modules.auth.dependencies import RoleChecker
from app.modules.jobs.manager import job_store
from app.modules.jobs.schemas import AskJobAccepted

router = APIRouter(prefix="/api/v1/queries", tags=["jobs"])

allowed_roles = RoleChecker(("viewer", "analyst", "admin"))

SettingsDep = Annotated[Settings, Depends(get_settings)]


async def run_ask_job(
    job_id: UUID,
    user_id: UUID,
    request: AskRequest,
    settings: Settings,
) -> None:
    """Ejecuta el pipeline en segundo plano y publica sus eventos."""

    async def progress(state: str) -> None:
        await job_store.status(job_id, state)

    try:
        async with SessionFactory() as session:
            service = AskService(UnitOfWork(session), settings, get_llm_provider(settings))
            result = await service.ask(user_id, request, progress)
        await job_store.complete(job_id, result)
    except AppError as exc:
        await job_store.fail(
            job_id,
            ErrorBody(code=exc.code, message=exc.message, details=exc.details),
        )
    except Exception as exc:
        await job_store.fail(
            job_id,
            ErrorBody(
                code=ErrorCode.INTERNAL_ERROR,
                message="No se pudo procesar la consulta",
                details={"reason": type(exc).__name__},
            ),
        )


@router.post("/ask", status_code=status.HTTP_202_ACCEPTED, response_model=AskJobAccepted)
async def enqueue_ask(
    request: AskRequest,
    background: BackgroundTasks,
    user: Annotated[User, Depends(allowed_roles)],
    settings: SettingsDep,
) -> AskJobAccepted:
    """Encola una consulta y devuelve el identificador del trabajo."""
    job_id = job_store.create()
    background.add_task(run_ask_job, job_id, user.id, request, settings)
    return AskJobAccepted(job_id=job_id)
