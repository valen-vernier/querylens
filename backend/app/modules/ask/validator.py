"""Validación estática y construcción segura de consultas SELECT."""

from __future__ import annotations

from dataclasses import dataclass
from typing import NoReturn

import sqlglot
from sqlglot import exp

from app.core.config import Settings
from app.core.errors import AppError, ErrorCode

FORBIDDEN_NODES: tuple[type[exp.Expression], ...] = (
    exp.Insert,
    exp.Update,
    exp.Delete,
    exp.Create,
    exp.Drop,
    exp.Alter,
    exp.TruncateTable,
    exp.Merge,
    exp.Command,
    exp.Copy,
    exp.Grant,
    exp.Revoke,
    exp.Commit,
    exp.Rollback,
    exp.Transaction,
    exp.Set,
    exp.Use,
    exp.Lock,
    exp.Into,
)

FORBIDDEN_FUNCTIONS = frozenset(
    {
        "pg_sleep",
        "pg_read_file",
        "pg_ls_dir",
        "pg_stat_file",
        "pg_execute_server_program",
        "lo_import",
        "lo_export",
        "dblink",
        "set_config",
        "current_setting",
        "pg_terminate_backend",
        "pg_cancel_backend",
    }
)


@dataclass(frozen=True)
class ValidatedSQL:
    """Consulta validada, con límite aplicado y tablas referenciadas."""

    sql: str
    limit: int
    tables: tuple[str, ...]


def validate_sql(
    raw_sql: str,
    settings: Settings,
    requested_limit: int | None = None,
) -> ValidatedSQL:
    """Valida una única SELECT sobre `demo` y garantiza un límite seguro."""
    statements = [statement for statement in sqlglot.parse(raw_sql, read="postgres") if statement]
    if len(statements) != 1:
        _reject("Se permite una única sentencia SQL")
    statement = statements[0]
    if not isinstance(statement, exp.Select):
        _reject("Solo se permiten consultas SELECT")

    tables: list[str] = []
    for node in statement.walk():
        if isinstance(node, FORBIDDEN_NODES):
            _reject("La consulta contiene una operación no permitida")
        if isinstance(node, exp.Func) and node.name.lower() in FORBIDDEN_FUNCTIONS:
            _reject("La consulta usa una función no permitida")
        if isinstance(node, exp.Table):
            if node.catalog:
                _reject("No se permite especificar un catálogo")
            if node.db and node.db != settings.demo_schema:
                _reject("Solo se permite consultar el esquema demo")
            tables.append(f"{node.db}.{node.name}" if node.db else node.name)

    limit = _resolve_limit(statement, settings, requested_limit)
    statement.set("limit", exp.Limit(expression=exp.Literal.number(limit)))
    return ValidatedSQL(sql=statement.sql(dialect="postgres"), limit=limit, tables=tuple(tables))


def _resolve_limit(
    statement: exp.Select,
    settings: Settings,
    requested_limit: int | None,
) -> int:
    """Obtiene el límite efectivo sin superar el máximo configurado."""
    parsed_limit = _literal_limit(statement) if statement.args.get("limit") is not None else None
    if requested_limit is not None:
        if requested_limit > settings.max_query_limit:
            _reject("El límite solicitado supera el máximo permitido")
        limit = min(requested_limit, parsed_limit) if parsed_limit else requested_limit
    elif parsed_limit is not None:
        if parsed_limit > settings.max_query_limit:
            _reject("El límite de la consulta supera el máximo permitido")
        limit = parsed_limit
    else:
        limit = settings.default_query_limit
    return limit


def _literal_limit(statement: exp.Select) -> int:
    """Lee un límite numérico literal o lo rechaza."""
    limit_node = statement.args.get("limit")
    expression = limit_node.expression if isinstance(limit_node, exp.Limit) else None
    if not isinstance(expression, exp.Literal) or not expression.is_int:
        _reject("El límite debe ser un número entero literal")
    value = int(expression.this or 0)
    if value <= 0:
        _reject("El límite debe ser mayor que cero")
    return value


def _reject(reason: str) -> NoReturn:
    """Lanza el error de dominio asociado a SQL inválido."""
    raise AppError(
        ErrorCode.INVALID_SQL,
        "La consulta generada no es segura",
        details={"reason": reason},
    )
