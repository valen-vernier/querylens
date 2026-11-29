"""Pruebas del endpoint asíncrono `POST /api/v1/queries/ask`."""

from __future__ import annotations

from uuid import UUID, uuid4

import httpx
import pytest
from app.core.config import Settings
from app.db.models import Role, User
from app.main import app
from app.modules.ask.schemas import AskRequest, AskResponse
from app.modules.jobs import router as jobs_router
from app.modules.jobs.manager import job_store
from fastapi import status


def fake_user() -> User:
    """Construye un usuario viewer para las pruebas."""
    return User(
        id=uuid4(),
        email="viewer@example.com",
        hashed_password="hash",
        roles=[Role(id=1, name="viewer")],
    )


def fake_result(question: str) -> AskResponse:
    """Construye un resultado determinista de consulta."""
    return AskResponse(
        id=uuid4(),
        question=question,
        generated_sql="SELECT 1 AS answer LIMIT 100",
        limit=100,
        columns=["answer"],
        rows=[{"answer": 1}],
        row_count=1,
        duration_ms=1,
    )


async def test_enqueue_ask_publishes_full_mock_sequence(monkeypatch: pytest.MonkeyPatch) -> None:
    """El encolado con MockProvider produce la secuencia completa de eventos."""
    job_store.clear()
    monkeypatch.setattr(jobs_router, "run_ask_job", publish_mock_sequence)
    app.dependency_overrides[jobs_router.allowed_roles] = fake_user

    try:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post("/api/v1/queries/ask", json={"question": "dame un número"})

        assert response.status_code == status.HTTP_202_ACCEPTED
        body = response.json()
        assert body["status"] == "received"
        job_id = UUID(body["job_id"])
        assert job_store.statuses(job_id) == [
            "received",
            "generating_sql",
            "validating",
            "executing",
            "done",
        ]
        streamed = [message async for message in job_store.stream(job_id)]
        assert [message["type"] for message in streamed] == [
            "status",
            "status",
            "status",
            "status",
            "status",
            "result",
        ]
        assert streamed[-1]["data"]["generated_sql"] == "SELECT 1 AS answer LIMIT 100"
    finally:
        app.dependency_overrides.pop(jobs_router.allowed_roles, None)
        job_store.clear()


async def publish_mock_sequence(
    job_id: UUID,
    _user_id: UUID,
    request: AskRequest,
    _settings: Settings,
) -> None:
    """Imita al job real con el proveedor MockProvider."""
    for state in ("generating_sql", "validating", "executing"):
        await job_store.status(job_id, state)
    await job_store.complete(job_id, fake_result(request.question))
