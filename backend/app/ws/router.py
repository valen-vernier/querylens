"""Canal WebSocket de consultas con progreso en tiempo real."""

from __future__ import annotations

from typing import cast
from uuid import UUID

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, status
from pydantic import ValidationError

from app.core.config import Settings, get_settings
from app.core.errors import AppError, ErrorBody, ErrorCode
from app.core.llm import get_llm_provider
from app.db.models import User
from app.db.session import SessionFactory
from app.db.uow import UnitOfWork
from app.modules.ask.schemas import AskRequest
from app.modules.ask.service import AskService, ProgressCallback
from app.modules.auth.repository import AuthRepository
from app.modules.auth.tokens import decode_token
from app.modules.jobs.manager import job_store
from app.ws.schemas import ErrorMessage, ResultMessage, StatusMessage

router = APIRouter()
ALLOWED_ROLES = frozenset({"viewer", "analyst", "admin"})


async def authenticate_socket(websocket: WebSocket, settings: Settings) -> User:
    """Resuelve el usuario del token de query string o del header Authorization."""
    token = websocket.query_params.get("token")
    if token is None:
        header = websocket.headers.get("authorization", "")
        token = header[7:].strip() if header.lower().startswith("bearer ") else None
    if not token:
        raise AppError(
            ErrorCode.AUTHENTICATION_ERROR,
            "Se requiere un token de acceso",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )
    payload = decode_token(token, settings, "access")
    async with SessionFactory() as session:
        user = await AuthRepository(session).get_by_id(UUID(payload.sub))
    if user is None or not user.is_active:
        raise AppError(
            ErrorCode.AUTHENTICATION_ERROR,
            "Usuario no válido o inactivo",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )
    if not {role.name for role in user.roles}.intersection(ALLOWED_ROLES):
        raise AppError(
            ErrorCode.AUTHORIZATION_ERROR,
            "El usuario no tiene permisos para esta operación",
            status_code=status.HTTP_403_FORBIDDEN,
        )
    return user


async def run_stream(
    settings: Settings,
    user_id: UUID,
    request: AskRequest,
    progress: ProgressCallback,
) -> ResultMessage:
    """Ejecuta el pipeline de consulta con una conexión propia."""
    async with SessionFactory() as session:
        service = AskService(UnitOfWork(session), settings, get_llm_provider(settings))
        result = await service.ask(user_id, request, progress)
    return ResultMessage(data=result)


@router.websocket("/ws/ask")
async def ask_socket(websocket: WebSocket) -> None:
    """Atiende preguntas o suscripciones a trabajos por WebSocket."""
    settings = get_settings()
    await websocket.accept()
    try:
        user = await authenticate_socket(websocket, settings)
        payload = cast(dict[str, object], await websocket.receive_json())

        job_id_value = payload.get("job_id")
        if isinstance(job_id_value, str):
            try:
                job_id = UUID(job_id_value)
            except ValueError as exc:
                raise AppError(
                    ErrorCode.VALIDATION_ERROR,
                    "El identificador del trabajo no es válido",
                    details={"job_id": job_id_value},
                ) from exc
            async for event in job_store.stream(job_id):
                await websocket.send_json(event)
            await websocket.close()
            return

        request = AskRequest.model_validate(payload)

        async def progress(state: str) -> None:
            await websocket.send_json(StatusMessage(status=state).model_dump())

        await progress("received")
        message = await run_stream(settings, user.id, request, progress)
        await websocket.send_json(message.model_dump(mode="json"))
        await websocket.close()
    except WebSocketDisconnect:
        return
    except ValidationError as exc:
        await _send_error(
            websocket,
            AppError(
                ErrorCode.VALIDATION_ERROR,
                "La solicitud WebSocket contiene datos inválidos",
                details={"errors": exc.errors()},
            ),
        )
    except AppError as exc:
        await _send_error(websocket, exc)
    except Exception as exc:
        await _send_error(
            websocket,
            AppError(
                ErrorCode.INTERNAL_ERROR,
                "No se pudo procesar la consulta",
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                details={"reason": type(exc).__name__},
            ),
        )


async def _send_error(websocket: WebSocket, error: AppError) -> None:
    """Serializa un error de dominio en el canal WebSocket."""
    message = ErrorMessage(
        error=ErrorBody(code=error.code, message=error.message, details=error.details)
    )
    await websocket.send_json(message.model_dump(mode="json"))
    await websocket.close()
