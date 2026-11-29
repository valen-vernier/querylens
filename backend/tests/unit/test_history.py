"""Pruebas del servicio de historial y consultas guardadas."""

from __future__ import annotations

from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest
from app.core.config import Settings
from app.core.errors import AppError, ErrorCode
from app.modules.execution.schemas import ChartSuggestion, ExecutionResult
from app.modules.history.schemas import SavedQueryCreate, SavedQueryUpdate
from app.modules.history.service import HistoryService

settings = Settings(_env_file=None)


def saved_row(
    name: str = "Ventas", sql: str = "SELECT * FROM demo.orders LIMIT 5"
) -> SimpleNamespace:
    """Construye una fila simulada de consulta guardada."""
    now = datetime.now(UTC)
    return SimpleNamespace(
        id=uuid4(),
        user_id=uuid4(),
        name=name,
        sql=sql,
        description=None,
        question="¿Cuántas ventas?",
        tags=["ventas"],
        visibility="private",
        created_at=now,
        updated_at=now,
    )


class FakeHistoryRepository:
    """Repositorio simulado con respuestas deterministas."""

    def __init__(self, saved: list[SimpleNamespace] | None = None) -> None:
        self.saved = saved or []
        self.deleted: list[SimpleNamespace] = []

    async def list_history(
        self, user_id: object, limit: int, offset: int
    ) -> tuple[list[object], int]:
        """Devuelve una fila de historial simulada."""
        del user_id, limit, offset
        row = SimpleNamespace(
            id=uuid4(),
            question="¿Cuántas ventas hubo?",
            generated_sql="SELECT 1 LIMIT 100",
            status="done",
            duration_ms=5,
            error_message=None,
            created_at=datetime.now(UTC),
            finished_at=datetime.now(UTC),
        )
        return [row], 1

    async def get_history(self, user_id: object, history_id: object) -> object | None:
        """No encuentra historial en estas pruebas."""
        del user_id, history_id
        return None

    async def list_saved(
        self, user_id: object, limit: int, offset: int
    ) -> tuple[list[object], int]:
        """Devuelve las consultas guardadas simuladas."""
        del user_id, limit, offset
        return self.saved, len(self.saved)

    async def get_saved(self, user_id: object, saved_id: object) -> SimpleNamespace | None:
        """Busca una consulta guardada por identificador."""
        del user_id
        return next((row for row in self.saved if row.id == saved_id), None)

    async def get_saved_by_name(self, user_id: object, name: str) -> SimpleNamespace | None:
        """Busca una consulta guardada por nombre."""
        del user_id
        return next((row for row in self.saved if row.name == name), None)

    async def create_saved(self, user_id: object, request: SavedQueryCreate) -> SimpleNamespace:
        """Crea una fila simulada."""
        row = saved_row(request.name, request.sql)
        row.question = request.question
        row.tags = request.tags
        row.visibility = request.visibility
        self.saved.append(row)
        return row

    def update_saved(self, saved: SimpleNamespace, request: SavedQueryUpdate) -> None:
        """Aplica cambios simulados."""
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

    async def delete_saved(self, saved: SimpleNamespace) -> None:
        """Registra la eliminación simulada."""
        self.deleted.append(saved)


class FakeAuditRepository:
    """Registro de auditoría simulado."""

    def __init__(self) -> None:
        self.actions: list[str] = []

    async def add_audit(self, **kwargs: object) -> None:
        """Guarda la acción recibida."""
        self.actions.append(str(kwargs.get("action")))


class FakeExecutor:
    """Ejecutor simulado para consultas guardadas."""

    async def execute(
        self, sql: str, _settings: Settings, explain: bool = False
    ) -> ExecutionResult:
        """Devuelve un resultado fijo."""
        return ExecutionResult(
            columns=["id"],
            rows=[{"id": 1}],
            row_count=1,
            duration_ms=1,
            chart=ChartSuggestion(kind="metric", y="id"),
            explain=["Seq Scan"] if explain else None,
        )


def build_service(
    saved: list[SimpleNamespace] | None = None,
) -> tuple[HistoryService, FakeHistoryRepository, FakeAuditRepository, AsyncMock]:
    """Construye el servicio con dependencias simuladas."""
    commit = AsyncMock()
    service = HistoryService(
        SimpleNamespace(session=MagicMock(), commit=commit),  # type: ignore[arg-type]
        settings,
        FakeExecutor(),  # type: ignore[arg-type]
    )
    repository = FakeHistoryRepository(saved)
    audit = FakeAuditRepository()
    service.repository = repository  # type: ignore[assignment]
    service.audit_repository = audit  # type: ignore[assignment]
    return service, repository, audit, commit


async def test_list_history_and_saved_queries() -> None:
    """El servicio devuelve listas paginadas y totales."""
    service, _, _, _ = build_service([saved_row()])

    history = await service.list_history(uuid4(), 10, 0)
    saved = await service.list_saved(uuid4(), 10, 0)

    assert history.total == 1
    assert history.items[0].status == "done"
    assert saved.total == 1
    assert saved.items[0].name == "Ventas"


async def test_get_history_not_found() -> None:
    """Un historial ajeno se traduce en 404."""
    service, _, _, _ = build_service()

    with pytest.raises(AppError) as exc_info:
        await service.get_history(uuid4(), uuid4())

    assert exc_info.value.code == ErrorCode.NOT_FOUND


async def test_create_saved_query_validates_sql_and_audits() -> None:
    """Crear una consulta guardada valida, audita y confirma."""
    service, _, audit, commit = build_service()

    result = await service.create_saved(
        uuid4(), SavedQueryCreate(name="Ventas", sql="SELECT * FROM demo.orders LIMIT 5")
    )

    assert result.name == "Ventas"
    assert audit.actions == ["save_query"]
    commit.assert_awaited_once()


async def test_create_saved_query_rejects_malicious_sql() -> None:
    """Una consulta peligrosa no se guarda."""
    service, repository, _, _ = build_service()

    with pytest.raises(AppError) as exc_info:
        await service.create_saved(
            uuid4(), SavedQueryCreate(name="Evil", sql="DELETE FROM demo.orders")
        )

    assert exc_info.value.code == ErrorCode.INVALID_SQL
    assert repository.saved == []


async def test_create_saved_query_rejects_duplicate_name() -> None:
    """El nombre debe ser único por usuario."""
    service, _, _, _ = build_service([saved_row()])

    with pytest.raises(AppError) as exc_info:
        await service.create_saved(uuid4(), SavedQueryCreate(name="Ventas", sql="SELECT 1 LIMIT 5"))

    assert exc_info.value.code == ErrorCode.CONFLICT


async def test_update_saved_query_applies_changes() -> None:
    """La actualización parcial respeta cambios de nombre y SQL."""
    row = saved_row()
    service, _, _, commit = build_service([row])

    result = await service.update_saved(
        row.user_id, row.id, SavedQueryUpdate(name="Nuevo", sql="SELECT 1 LIMIT 10")
    )

    assert result.name == "Nuevo"
    assert result.sql == "SELECT 1 LIMIT 10"
    commit.assert_awaited_once()


async def test_delete_saved_query() -> None:
    """La eliminación elimina la fila y registra auditoría."""
    row = saved_row()
    service, repository, audit, commit = build_service([row])

    await service.delete_saved(row.user_id, row.id)

    assert repository.deleted == [row]
    assert audit.actions == ["delete_query"]
    commit.assert_awaited_once()


async def test_execute_saved_query_uses_guard_and_executor() -> None:
    """La ejecución de una consulta guardada pasa por el guardián."""
    row = saved_row()
    service, _, audit, commit = build_service([row])

    result = await service.execute_saved(uuid4(), row.id, 5, True)

    assert result.sql.endswith("LIMIT 5")
    assert result.explain == ["Seq Scan"]
    assert audit.actions == ["execute_saved_query"]
    commit.assert_awaited_once()


async def test_create_saved_query_stores_phase7_metadata() -> None:
    """La creación conserva pregunta, etiquetas normalizadas y visibilidad."""
    service, repository, _, _ = build_service()

    result = await service.create_saved(
        uuid4(),
        SavedQueryCreate(
            name="Ventas",
            sql="SELECT 1 FROM demo.orders LIMIT 5",
            question="¿Cuántas ventas?",
            tags=[" ventas ", " mensual "],
            visibility="shared",
        ),
    )

    assert result.question == "¿Cuántas ventas?"
    assert result.tags == ["ventas", "mensual"]
    assert result.visibility == "shared"
    assert repository.saved[0].visibility == "shared"


async def test_shared_query_can_be_executed_by_another_user() -> None:
    """Una consulta compartida puede ejecutarse desde otro usuario."""
    row = saved_row()
    row.visibility = "shared"
    service, _, _, _ = build_service([row])

    result = await service.execute_saved(uuid4(), row.id, 5, False)

    assert result.row_count == 1


async def test_shared_query_cannot_be_updated_by_another_user() -> None:
    """La visibilidad compartida no habilita escrituras para otros usuarios."""
    row = saved_row()
    row.visibility = "shared"
    service, _, _, _ = build_service([row])

    with pytest.raises(AppError) as exc_info:
        await service.update_saved(uuid4(), row.id, SavedQueryUpdate(name="Ajena"))

    assert exc_info.value.code == ErrorCode.NOT_FOUND


async def test_stored_malicious_sql_is_revalidated_on_execute() -> None:
    """Una SQL peligrosa persistida se rechaza al ejecutarse."""
    row = saved_row(sql="DELETE FROM demo.orders")
    service, _, _, _ = build_service([row])

    with pytest.raises(AppError) as exc_info:
        await service.execute_saved(row.user_id, row.id, None, False)

    assert exc_info.value.code == ErrorCode.INVALID_SQL


async def test_update_saved_query_audits_change() -> None:
    """Actualizar una consulta guardada genera un evento de auditoría."""
    row = saved_row()
    service, _, audit, _ = build_service([row])

    await service.update_saved(row.user_id, row.id, SavedQueryUpdate(name="Renombrada"))

    assert audit.actions == ["update_query"]
