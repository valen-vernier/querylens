"""Metadatos de Fase 7 para consultas guardadas y widgets.

Revision ID: 20261129a003
Revises: 20261128a002
Create Date: 2026-11-29
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20261129a003"
down_revision: str | None = "20261128a002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SCHEMA = "app"


def upgrade() -> None:
    """Añade pregunta, etiquetas, visibilidad, grilla y configuración de ejes."""
    op.add_column(
        "saved_queries", sa.Column("question", sa.String(length=1000), nullable=True), schema=SCHEMA
    )
    op.add_column(
        "saved_queries",
        sa.Column(
            "tags",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default="[]",
        ),
        schema=SCHEMA,
    )
    op.add_column(
        "saved_queries",
        sa.Column("visibility", sa.String(length=12), nullable=False, server_default="private"),
        schema=SCHEMA,
    )
    op.create_check_constraint(
        "ck_saved_queries_visibility",
        "saved_queries",
        "visibility IN ('private', 'shared')",
        schema=SCHEMA,
    )

    op.add_column(
        "dashboards",
        sa.Column("grid_columns", sa.Integer(), nullable=False, server_default="12"),
        schema=SCHEMA,
    )
    op.add_column(
        "dashboards",
        sa.Column("row_height", sa.Integer(), nullable=False, server_default="80"),
        schema=SCHEMA,
    )
    op.create_check_constraint(
        "ck_dashboards_grid_columns",
        "dashboards",
        "grid_columns BETWEEN 1 AND 24",
        schema=SCHEMA,
    )
    op.create_check_constraint(
        "ck_dashboards_row_height",
        "dashboards",
        "row_height BETWEEN 20 AND 400",
        schema=SCHEMA,
    )

    op.add_column(
        "dashboard_widgets",
        sa.Column(
            "axes",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default="{}",
        ),
        schema=SCHEMA,
    )
    op.add_column(
        "dashboard_widgets",
        sa.Column("width", sa.Integer(), nullable=False, server_default="6"),
        schema=SCHEMA,
    )
    op.add_column(
        "dashboard_widgets",
        sa.Column("height", sa.Integer(), nullable=False, server_default="4"),
        schema=SCHEMA,
    )
    op.create_check_constraint(
        "ck_dashboard_widgets_width",
        "dashboard_widgets",
        "width BETWEEN 1 AND 12",
        schema=SCHEMA,
    )
    op.create_check_constraint(
        "ck_dashboard_widgets_height",
        "dashboard_widgets",
        "height BETWEEN 1 AND 6",
        schema=SCHEMA,
    )


def downgrade() -> None:
    """Elimina las columnas y constraints añadidos por esta revisión."""
    op.drop_constraint(
        "ck_dashboard_widgets_height", "dashboard_widgets", schema=SCHEMA, type_="check"
    )
    op.drop_constraint(
        "ck_dashboard_widgets_width", "dashboard_widgets", schema=SCHEMA, type_="check"
    )
    op.drop_column("dashboard_widgets", "height", schema=SCHEMA)
    op.drop_column("dashboard_widgets", "width", schema=SCHEMA)
    op.drop_column("dashboard_widgets", "axes", schema=SCHEMA)

    op.drop_constraint("ck_dashboards_row_height", "dashboards", schema=SCHEMA, type_="check")
    op.drop_constraint("ck_dashboards_grid_columns", "dashboards", schema=SCHEMA, type_="check")
    op.drop_column("dashboards", "row_height", schema=SCHEMA)
    op.drop_column("dashboards", "grid_columns", schema=SCHEMA)

    op.drop_constraint("ck_saved_queries_visibility", "saved_queries", schema=SCHEMA, type_="check")
    op.drop_column("saved_queries", "visibility", schema=SCHEMA)
    op.drop_column("saved_queries", "tags", schema=SCHEMA)
    op.drop_column("saved_queries", "question", schema=SCHEMA)
