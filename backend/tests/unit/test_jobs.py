"""Pruebas del registro de trabajos asíncronos de consulta."""

from __future__ import annotations

from uuid import uuid4

import pytest
from app.core.errors import AppError, ErrorBody, ErrorCode
from app.modules.ask.schemas import AskResponse
from app.modules.jobs.manager import job_store


def sample_result() -> AskResponse:
    """Construye un resultado determinista de consulta."""
    return AskResponse(
        id=uuid4(),
        question="dame un número",
        generated_sql="SELECT 1 AS answer LIMIT 100",
        limit=100,
        columns=["answer"],
        rows=[{"answer": 1}],
        row_count=1,
        duration_ms=1,
    )


async def test_job_publishes_full_success_sequence() -> None:
    """Un trabajo reproduce la secuencia completa de estados y el resultado."""
    job_id = job_store.create()

    for state in ("generating_sql", "validating", "executing"):
        await job_store.status(job_id, state)
    await job_store.complete(job_id, sample_result())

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
    assert streamed[-1]["data"]["question"] == "dame un número"


async def test_job_failure_emits_one_error_status_and_envelope() -> None:
    """Un fallo publica un único estado de error y la envoltura unificada."""
    job_id = job_store.create()
    await job_store.status(job_id, "generating_sql")
    await job_store.status(job_id, "error")
    await job_store.fail(
        job_id,
        ErrorBody(code=ErrorCode.INVALID_SQL, message="SQL rechazado", details={"sql": "DELETE"}),
    )

    assert job_store.statuses(job_id) == ["received", "generating_sql", "error"]
    streamed = [message async for message in job_store.stream(job_id)]
    assert streamed[-1]["type"] == "error"
    assert streamed[-1]["error"]["code"] == "invalid_sql"


async def test_job_stream_waits_for_live_events() -> None:
    """Un suscriptor recibe los eventos publicados después de conectarse."""
    job_id = job_store.create()
    stream = job_store.stream(job_id)
    iterator = stream.__aiter__()

    assert await iterator.__anext__() == {"type": "status", "status": "received"}
    await job_store.complete(job_id, sample_result())
    remaining = [message async for message in iterator]

    assert [message["type"] for message in remaining] == ["status", "result"]
    await stream.aclose()


async def test_unknown_job_raises_unified_not_found() -> None:
    """Consultar un trabajo inexistente devuelve un error de dominio."""
    with pytest.raises(AppError) as exc_info:
        await job_store.status(uuid4(), "done")

    assert exc_info.value.code == ErrorCode.NOT_FOUND


def test_clear_removes_all_jobs() -> None:
    """El registro puede vaciarse para aislar pruebas."""
    job_id = job_store.create()

    job_store.clear()

    with pytest.raises(AppError) as exc_info:
        job_store.statuses(job_id)
    assert exc_info.value.code == ErrorCode.NOT_FOUND
