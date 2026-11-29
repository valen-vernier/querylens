"""Pruebas del flujo WebSocket de consultas."""

from __future__ import annotations

from uuid import uuid4

import pytest
from app.core.config import Settings
from app.core.errors import AppError, ErrorCode
from app.db.models import Role, User
from app.modules.ask.schemas import AskRequest, AskResponse
from app.modules.execution.schemas import ChartSuggestion
from app.modules.jobs.manager import job_store
from app.ws import router as ws_router
from app.ws.schemas import ResultMessage

settings = Settings(_env_file=None)


class FakeWebSocket:
    """Canal WebSocket simulado."""

    def __init__(self, incoming: list[dict[str, object]] | None = None) -> None:
        self.query_params: dict[str, str] = {}
        self.headers: dict[str, str] = {}
        self.incoming = incoming or [{"question": "dame un número"}]
        self.sent: list[dict[str, object]] = []
        self.closed = False

    async def accept(self) -> None:
        """Acepta la conexión."""

    async def receive_json(self) -> dict[str, object]:
        """Devuelve el siguiente mensaje recibido."""
        return self.incoming.pop(0)

    async def send_json(self, message: dict[str, object]) -> None:
        """Registra el mensaje enviado."""
        self.sent.append(message)

    async def close(self, code: int = 1000) -> None:
        """Marca el canal como cerrado."""
        self.closed = True


def fake_user() -> User:
    """Construye un usuario viewer."""
    return User(
        id=uuid4(),
        email="viewer@example.com",
        hashed_password="hash",
        roles=[Role(id=1, name="viewer")],
    )


def result_message() -> ResultMessage:
    """Construye un resultado de consulta."""
    return ResultMessage(
        data=AskResponse(
            id=uuid4(),
            question="dame un número",
            generated_sql="SELECT 1 AS answer LIMIT 100",
            limit=100,
            columns=["answer"],
            rows=[{"answer": 1}],
            row_count=1,
            duration_ms=1,
            chart=ChartSuggestion(kind="metric", y="answer"),
        )
    )


async def test_websocket_streams_statuses_and_result(monkeypatch: pytest.MonkeyPatch) -> None:
    """El canal envía estados, resultado y cierre limpio."""
    websocket = FakeWebSocket()

    async def authenticate(_websocket: FakeWebSocket, _settings: Settings) -> User:
        return fake_user()

    async def run_stream(
        _settings: Settings,
        _user_id: object,
        _request: AskRequest,
        progress: object,
    ) -> ResultMessage:
        await progress("generating_sql")  # type: ignore[operator]
        await progress("validating")  # type: ignore[operator]
        await progress("done")  # type: ignore[operator]
        return result_message()

    monkeypatch.setattr(ws_router, "authenticate_socket", authenticate)
    monkeypatch.setattr(ws_router, "run_stream", run_stream)
    monkeypatch.setattr(ws_router, "get_settings", lambda: settings)

    await ws_router.ask_socket(websocket)  # type: ignore[arg-type]

    assert [message["type"] for message in websocket.sent] == [
        "status",
        "status",
        "status",
        "status",
        "result",
    ]
    assert websocket.sent[0]["status"] == "received"
    assert websocket.sent[1]["status"] == "generating_sql"
    assert websocket.sent[-1]["data"]["chart"]["kind"] == "metric"
    assert websocket.closed is True


async def test_websocket_sends_unified_auth_error(monkeypatch: pytest.MonkeyPatch) -> None:
    """Un token inválido se envía con la envoltura de error única."""
    websocket = FakeWebSocket()

    async def authenticate(_websocket: FakeWebSocket, _settings: Settings) -> User:
        raise AppError(
            ErrorCode.AUTHENTICATION_ERROR,
            "Se requiere un token de acceso",
            status_code=401,
        )

    monkeypatch.setattr(ws_router, "authenticate_socket", authenticate)
    monkeypatch.setattr(ws_router, "get_settings", lambda: settings)

    await ws_router.ask_socket(websocket)  # type: ignore[arg-type]

    assert websocket.sent[0]["error"]["code"] == "authentication_error"
    assert websocket.closed is True


async def test_websocket_rejects_invalid_payload(monkeypatch: pytest.MonkeyPatch) -> None:
    """Una pregunta vacía se traduce en error de validación."""
    websocket = FakeWebSocket([{"question": ""}])

    async def authenticate(_websocket: FakeWebSocket, _settings: Settings) -> User:
        return fake_user()

    monkeypatch.setattr(ws_router, "authenticate_socket", authenticate)
    monkeypatch.setattr(ws_router, "get_settings", lambda: settings)

    await ws_router.ask_socket(websocket)  # type: ignore[arg-type]

    assert websocket.sent[0]["error"]["code"] == "validation_error"
    assert websocket.closed is True


async def test_websocket_replays_job_events(monkeypatch: pytest.MonkeyPatch) -> None:
    """Una suscripción por job_id reproduce la secuencia completa del trabajo."""
    job_store.clear()
    job_id = job_store.create()
    for state in ("generating_sql", "validating", "executing"):
        await job_store.status(job_id, state)
    await job_store.complete(job_id, result_message().data)
    websocket = FakeWebSocket([{"job_id": str(job_id)}])

    async def authenticate(_websocket: FakeWebSocket, _settings: Settings) -> User:
        return fake_user()

    monkeypatch.setattr(ws_router, "authenticate_socket", authenticate)
    monkeypatch.setattr(ws_router, "get_settings", lambda: settings)

    try:
        await ws_router.ask_socket(websocket)  # type: ignore[arg-type]

        assert [message["type"] for message in websocket.sent] == [
            "status",
            "status",
            "status",
            "status",
            "status",
            "result",
        ]
        assert [message.get("status") for message in websocket.sent[:5]] == [
            "received",
            "generating_sql",
            "validating",
            "executing",
            "done",
        ]
        assert websocket.closed is True
    finally:
        job_store.clear()
