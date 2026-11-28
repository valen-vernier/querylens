"""Validador AST que garantiza una única SELECT segura sobre `demo`."""

from __future__ import annotations

from typing import NoReturn

import sqlglot
from sqlglot import exp

from app.core.config import Settings
from app.core.errors import AppError, ErrorCode
from app.modules.sql_guard.schemas import ValidatedSQL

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
    exp.Analyze,
)

FORBIDDEN_FUNCTIONS = frozenset(
    {
        "pg_sleep",
        "pg_read_file",
        "pg_read_binary_file",
        "pg_ls_dir",
        "pg_stat_file",
        "pg_execute_server_program",
        "pg_terminate_backend",
        "pg_cancel_backend",
        "pg_advisory_lock",
        "pg_advisory_xact_lock",
        "pg_create_restore_point",
        "pg_switch_wal",
        "pg_rotate_logfile",
        "lo_import",
        "lo_export",
        "lo_get",
        "lo_put",
        "dblink",
        "dblink_connect",
        "dblink_exec",
        "dblink_open",
        "set_config",
        "current_setting",
        "txid_current",
        "pg_backend_pid",
        "pg_current_wal_lsn",
    }
)

ALLOWED_UNQUALIFIED_TABLES = frozenset(
    {
        "categories",
        "customers",
        "products",
        "orders",
        "order_items",
        "payments",
        "shipments",
        "v_sales_daily",
        "mv_top_products",
    }
)


def validate_sql(
    raw_sql: str,
    settings: Settings,
    requested_limit: int | None = None,
) -> ValidatedSQL:
    """Valida una única SELECT sobre `demo` y garantiza un límite seguro."""
    if not raw_sql.strip():
        _reject("La consulta está vacía")
    try:
        statements = [item for item in sqlglot.parse(raw_sql, read="postgres") if item is not None]
    except sqlglot.errors.ParseError as exc:
        _reject(f"SQL no analizable: {type(exc).__name__}")
    if len(statements) != 1:
        _reject("Se permite una única sentencia SQL")
    statement = statements[0]
    if not isinstance(statement, exp.Select):
        _reject("Solo se permiten consultas SELECT")

    cte_names = {cte.alias.lower() for cte in statement.find_all(exp.CTE) if cte.alias}
    tables: list[str] = []
    for node in statement.walk():
        if isinstance(node, FORBIDDEN_NODES):
            _reject("La consulta contiene una operación no permitida")
        if isinstance(node, exp.With) and node.args.get("recursive"):
            _reject("Las CTE recursivas no están permitidas")
        if isinstance(node, exp.Func) and node.name.lower() in FORBIDDEN_FUNCTIONS:
            _reject("La consulta usa una función no permitida")
        if isinstance(node, exp.Table):
            if not node.db and node.name.lower() in cte_names:
                continue
            _validate_table(node, settings.demo_schema)
            name = (node.db or settings.demo_schema).lower()
            tables.append(f"{name}.{node.name.lower()}")

    limit = _resolve_limit(statement, settings, requested_limit)
    statement.set("limit", exp.Limit(expression=exp.Literal.number(limit)))
    return ValidatedSQL(sql=statement.sql(dialect="postgres"), limit=limit, tables=tuple(tables))


def _validate_table(node: exp.Table, demo_schema: str) -> None:
    """Comprueba catálogo, esquema y nombre de cada tabla referenciada."""
    if node.catalog:
        _reject("No se permite especificar un catálogo")
    if node.db:
        if node.db.lower() != demo_schema.lower():
            _reject("Solo se permite consultar el esquema demo")
        return
    if node.name.lower() not in ALLOWED_UNQUALIFIED_TABLES:
        _reject("La tabla no pertenece a la lista blanca de demo")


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
        return min(requested_limit, parsed_limit) if parsed_limit else requested_limit
    if parsed_limit is not None:
        if parsed_limit > settings.max_query_limit:
            _reject("El límite de la consulta supera el máximo permitido")
        return parsed_limit
    return settings.default_query_limit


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
