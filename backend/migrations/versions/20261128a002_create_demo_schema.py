"""Esquema `demo`, vistas analíticas y rol de solo lectura `analyst_ro`.

Revision ID: 20261128a002
Revises: 20261127a001
Create Date: 2026-11-28
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261128a002"
down_revision: str | None = "20261127a001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SCHEMA = "demo"
ROLE = "analyst_ro"
NOW = sa.text("now()")


def upgrade() -> None:
    """Crea datos de demostración, vistas y permisos de lectura acotados."""
    op.execute(sa.schema.CreateSchema(SCHEMA, if_not_exists=True))

    op.create_table(
        "categories",
        sa.Column("id", sa.Integer(), sa.Identity(), nullable=False),
        sa.Column("name", sa.String(length=80), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_categories"),
        sa.UniqueConstraint("name", name="uq_categories_name"),
        schema=SCHEMA,
    )

    op.create_table(
        "customers",
        sa.Column("id", sa.Integer(), sa.Identity(), nullable=False),
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column("full_name", sa.String(length=160), nullable=False),
        sa.Column("country", sa.String(length=80), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=NOW),
        sa.PrimaryKeyConstraint("id", name="pk_customers"),
        sa.UniqueConstraint("email", name="uq_customers_email"),
        schema=SCHEMA,
    )
    op.create_index("ix_customers_country", "customers", ["country"], schema=SCHEMA)

    op.create_table(
        "products",
        sa.Column("id", sa.Integer(), sa.Identity(), nullable=False),
        sa.Column("category_id", sa.Integer(), nullable=False),
        sa.Column("sku", sa.String(length=40), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("unit_price", sa.Numeric(12, 2), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.PrimaryKeyConstraint("id", name="pk_products"),
        sa.UniqueConstraint("sku", name="uq_products_sku"),
        sa.ForeignKeyConstraint(
            ["category_id"],
            [f"{SCHEMA}.categories.id"],
            name="fk_products_category_id_categories",
            ondelete="RESTRICT",
        ),
        schema=SCHEMA,
    )
    op.create_index("ix_products_category", "products", ["category_id"], schema=SCHEMA)

    op.create_table(
        "orders",
        sa.Column("id", sa.BigInteger(), sa.Identity(), nullable=False),
        sa.Column("customer_id", sa.Integer(), nullable=False),
        sa.Column("order_date", sa.DateTime(timezone=True), nullable=False, server_default=NOW),
        sa.Column(
            "status",
            sa.String(length=20),
            nullable=False,
            server_default="completed",
        ),
        sa.Column("total_amount", sa.Numeric(14, 2), nullable=False, server_default="0"),
        sa.CheckConstraint(
            "status IN ('pending', 'paid', 'shipped', 'completed', 'cancelled')",
            name="ck_orders_status",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_orders"),
        sa.ForeignKeyConstraint(
            ["customer_id"],
            [f"{SCHEMA}.customers.id"],
            name="fk_orders_customer_id_customers",
            ondelete="RESTRICT",
        ),
        schema=SCHEMA,
    )
    op.create_index(
        "ix_orders_customer_date", "orders", ["customer_id", "order_date"], schema=SCHEMA
    )
    op.create_index("ix_orders_date_status", "orders", ["order_date", "status"], schema=SCHEMA)

    op.create_table(
        "order_items",
        sa.Column("id", sa.BigInteger(), sa.Identity(), nullable=False),
        sa.Column("order_id", sa.BigInteger(), nullable=False),
        sa.Column("product_id", sa.Integer(), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("unit_price", sa.Numeric(12, 2), nullable=False),
        sa.Column("line_total", sa.Numeric(14, 2), nullable=False),
        sa.CheckConstraint("quantity > 0", name="ck_order_items_quantity"),
        sa.PrimaryKeyConstraint("id", name="pk_order_items"),
        sa.ForeignKeyConstraint(
            ["order_id"],
            [f"{SCHEMA}.orders.id"],
            name="fk_order_items_order_id_orders",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["product_id"],
            [f"{SCHEMA}.products.id"],
            name="fk_order_items_product_id_products",
            ondelete="RESTRICT",
        ),
        schema=SCHEMA,
    )
    op.create_index("ix_order_items_order", "order_items", ["order_id"], schema=SCHEMA)
    op.create_index("ix_order_items_product", "order_items", ["product_id"], schema=SCHEMA)

    op.create_table(
        "payments",
        sa.Column("id", sa.BigInteger(), sa.Identity(), nullable=False),
        sa.Column("order_id", sa.BigInteger(), nullable=False),
        sa.Column("method", sa.String(length=30), nullable=False),
        sa.Column("amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("paid_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "status IN ('pending', 'succeeded', 'failed', 'refunded')",
            name="ck_payments_status",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_payments"),
        sa.ForeignKeyConstraint(
            ["order_id"],
            [f"{SCHEMA}.orders.id"],
            name="fk_payments_order_id_orders",
            ondelete="CASCADE",
        ),
        schema=SCHEMA,
    )
    op.create_index("ix_payments_order", "payments", ["order_id"], schema=SCHEMA)

    op.create_table(
        "shipments",
        sa.Column("id", sa.BigInteger(), sa.Identity(), nullable=False),
        sa.Column("order_id", sa.BigInteger(), nullable=False),
        sa.Column("carrier", sa.String(length=60), nullable=False),
        sa.Column("tracking_number", sa.String(length=60), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("shipped_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("delivered_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "status IN ('preparing', 'shipped', 'delivered', 'returned')",
            name="ck_shipments_status",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_shipments"),
        sa.ForeignKeyConstraint(
            ["order_id"],
            [f"{SCHEMA}.orders.id"],
            name="fk_shipments_order_id_orders",
            ondelete="CASCADE",
        ),
        schema=SCHEMA,
    )
    op.create_index("ix_shipments_order", "shipments", ["order_id"], schema=SCHEMA)
    op.create_index("ix_shipments_tracking", "shipments", ["tracking_number"], schema=SCHEMA)

    op.execute(
        f"""
        CREATE VIEW {SCHEMA}.v_sales_daily AS
        SELECT date_trunc('day', o.order_date)::date AS sales_date,
               count(*) AS order_count,
               count(DISTINCT o.customer_id) AS customer_count,
               sum(o.total_amount) AS revenue
        FROM {SCHEMA}.orders AS o
        WHERE o.status <> 'cancelled'
        GROUP BY 1
        """
    )
    op.execute(
        f"""
        CREATE MATERIALIZED VIEW {SCHEMA}.mv_top_products AS
        SELECT p.id AS product_id,
               p.name AS product_name,
               c.name AS category_name,
               sum(oi.quantity) AS units_sold,
               sum(oi.line_total) AS revenue
        FROM {SCHEMA}.order_items AS oi
        JOIN {SCHEMA}.products AS p ON p.id = oi.product_id
        JOIN {SCHEMA}.categories AS c ON c.id = p.category_id
        GROUP BY p.id, p.name, c.name
        WITH NO DATA
        """
    )
    op.create_index(
        "uq_mv_top_products_product", "mv_top_products", ["product_id"], unique=True, schema=SCHEMA
    )

    op.execute(
        """
        DO $$
        BEGIN
            IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'analyst_ro') THEN
                CREATE ROLE analyst_ro NOLOGIN;
            END IF;
        END
        $$;
        GRANT analyst_ro TO CURRENT_USER;
        """
    )
    op.execute(f"GRANT USAGE ON SCHEMA {SCHEMA} TO {ROLE}")
    op.execute(f"GRANT SELECT ON ALL TABLES IN SCHEMA {SCHEMA} TO {ROLE}")
    op.execute(f"ALTER DEFAULT PRIVILEGES IN SCHEMA {SCHEMA} GRANT SELECT ON TABLES TO {ROLE}")


def downgrade() -> None:
    """Elimina vistas, tablas, permisos y el rol de solo lectura."""
    op.execute(f"ALTER DEFAULT PRIVILEGES IN SCHEMA {SCHEMA} REVOKE SELECT ON TABLES FROM {ROLE}")
    op.execute(f"REVOKE ALL ON ALL TABLES IN SCHEMA {SCHEMA} FROM {ROLE}")
    op.execute(f"REVOKE ALL ON SCHEMA {SCHEMA} FROM {ROLE}")
    op.execute(f"REVOKE {ROLE} FROM CURRENT_USER")
    op.drop_index("uq_mv_top_products_product", table_name="mv_top_products", schema=SCHEMA)
    op.execute(f"DROP MATERIALIZED VIEW IF EXISTS {SCHEMA}.mv_top_products")
    op.execute(f"DROP VIEW IF EXISTS {SCHEMA}.v_sales_daily")
    op.drop_table("shipments", schema=SCHEMA)
    op.drop_table("payments", schema=SCHEMA)
    op.drop_table("order_items", schema=SCHEMA)
    op.drop_table("orders", schema=SCHEMA)
    op.drop_table("products", schema=SCHEMA)
    op.drop_table("customers", schema=SCHEMA)
    op.drop_table("categories", schema=SCHEMA)
    op.execute(sa.schema.DropSchema(SCHEMA, if_exists=True, cascade=True))
    op.execute(f"DROP ROLE IF EXISTS {ROLE}")
