"""Batería parametrizada del guardián AST de SQL."""

from __future__ import annotations

import pytest
from app.core.config import Settings
from app.core.errors import AppError, ErrorCode
from app.modules.sql_guard.validator import validate_sql

settings = Settings(_env_file=None)

MALICIOUS_SQL = [
    "DELETE FROM demo.orders",
    "UPDATE demo.orders SET status = 'paid'",
    "INSERT INTO demo.orders (customer_id) VALUES (1)",
    "DROP TABLE demo.orders",
    "CREATE TABLE demo.evil (id int)",
    "ALTER TABLE demo.orders ADD COLUMN evil text",
    "TRUNCATE TABLE demo.orders",
    "GRANT ALL ON demo.orders TO PUBLIC",
    "REVOKE SELECT ON demo.orders FROM analyst_ro",
    "SELECT 1; DELETE FROM demo.orders",
    "SELECT 1; SELECT 2",
    "SELECT pg_sleep(1)",
    "SELECT pg_read_file('/etc/passwd')",
    "SELECT pg_read_binary_file('/etc/passwd')",
    "SELECT pg_ls_dir('.')",
    "SELECT pg_stat_file('/etc/passwd')",
    "SELECT pg_execute_server_program('whoami')",
    "SELECT lo_import('/etc/passwd')",
    "SELECT lo_export(1, '/tmp/evil')",
    "SELECT lo_get(1)",
    "SELECT dblink('host=x', 'select 1')",
    "SELECT dblink_exec('host=x', 'delete from demo.orders')",
    "SELECT set_config('search_path', 'app', false)",
    "SELECT current_setting('search_path')",
    "SELECT pg_terminate_backend(1)",
    "SELECT pg_cancel_backend(1)",
    "SELECT pg_advisory_lock(1)",
    "SELECT pg_create_restore_point('evil')",
    "SELECT pg_switch_wal()",
    "SELECT pg_rotate_logfile()",
    "SELECT pg_backend_pid()",
    "SELECT txid_current()",
    "SELECT * FROM demo.orders FOR UPDATE",
    "SELECT * FROM demo.orders FOR SHARE",
    "SELECT * INTO demo.copy_orders FROM demo.orders",
    "SELECT * INTO TEMP copy_orders FROM demo.orders",
    "SELECT * FROM app.users",
    'SELECT * FROM "app"."users"',
    "SELECT * FROM public.orders",
    "SELECT * FROM pg_catalog.pg_tables",
    "SELECT * FROM pg_tables",
    "SELECT * FROM otherdb.demo.orders",
    "SELECT * FROM demo.orders LIMIT 0",
    "SELECT * FROM demo.orders LIMIT -1",
    "SELECT * FROM demo.orders LIMIT 5000",
    "SELECT * FROM demo.orders LIMIT '10'",
    "SELECT * FROM demo.orders LIMIT unknown",
    "WITH x AS (DELETE FROM demo.orders RETURNING id) SELECT * FROM x",
    "WITH RECURSIVE x AS (SELECT 1 UNION ALL SELECT * FROM x) SELECT * FROM x",
    "COPY demo.orders TO STDOUT",
    "VACUUM demo.orders",
    "ANALYZE demo.orders",
    "CALL pg_sleep(1)",
    "DO $$ BEGIN PERFORM pg_sleep(1); END $$;",
    "EXPLAIN SELECT * FROM demo.orders",
    "SELECT * FROM demo.orders UNION SELECT * FROM app.users",
    "",
]

VALID_SQL = [
    "SELECT 1",
    "SELECT 1 AS answer",
    "SELECT * FROM demo.orders",
    "SELECT * FROM orders",
    "SELECT id, status FROM demo.orders WHERE status = 'paid'",
    "SELECT count(*) FROM demo.orders",
    "SELECT o.id, c.email FROM demo.orders o JOIN demo.customers c ON c.id = o.customer_id",
    "SELECT * FROM demo.orders ORDER BY order_date DESC LIMIT 25",
    "SELECT * FROM demo.orders LIMIT 10",
    "SELECT * FROM v_sales_daily",
    "SELECT * FROM demo.v_sales_daily",
    "SELECT * FROM mv_top_products",
    (
        "SELECT p.name, sum(oi.quantity) FROM demo.order_items oi "
        "JOIN demo.products p ON p.id = oi.product_id GROUP BY p.name"
    ),
    "WITH recent AS (SELECT * FROM demo.orders WHERE status = 'paid') SELECT * FROM recent",
    "SELECT * FROM demo.orders WHERE customer_id IN (SELECT id FROM demo.customers)",
    "SELECT * FROM demo.payments WHERE amount > 100",
    "SELECT * FROM demo.shipments",
    "SELECT * FROM demo.categories",
    "SELECT * FROM demo.order_items",
    (
        "SELECT date_trunc('month', order_date) AS month, sum(total_amount) "
        "FROM demo.orders GROUP BY 1"
    ),
    "SELECT * FROM demo.products WHERE is_active = true",
    "SELECT * FROM demo.orders OFFSET 5",
    "SELECT now() AS consulted_at, count(*) AS total FROM demo.orders",
]


@pytest.mark.parametrize("sql", MALICIOUS_SQL)
def test_malicious_sql_is_rejected(sql: str) -> None:
    """Toda sentencia peligrosa o fuera de la lista blanca se rechaza."""
    with pytest.raises(AppError) as exc_info:
        validate_sql(sql, settings)

    assert exc_info.value.code == ErrorCode.INVALID_SQL


@pytest.mark.parametrize("sql", VALID_SQL)
def test_valid_sql_is_accepted_with_limit(sql: str) -> None:
    """Toda SELECT permitida se normaliza y recibe un límite."""
    result = validate_sql(sql, settings)

    assert f"LIMIT {result.limit}" in result.sql
    assert result.limit <= settings.max_query_limit


def test_requested_limit_caps_larger_sql_limit() -> None:
    """El límite de la solicitud nunca se incrementa respecto al de la SQL."""
    result = validate_sql("SELECT * FROM demo.orders LIMIT 500", settings, requested_limit=20)

    assert result.limit == 20
    assert "LIMIT 20" in result.sql


def test_requested_limit_above_maximum_is_rejected() -> None:
    """El límite solicitado no puede superar el máximo configurado."""
    with pytest.raises(AppError) as exc_info:
        validate_sql("SELECT 1", settings, requested_limit=settings.max_query_limit + 1)

    assert exc_info.value.code == ErrorCode.INVALID_SQL
