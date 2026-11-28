"""Consultas al catálogo del sistema para el esquema `demo`."""

from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.engine import RowMapping
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.modules.schema_catalog.schemas import (
    ColumnInfo,
    IndexInfo,
    KeyInfo,
    KeyKind,
    RelationKind,
    TableInfo,
)


def _mapping(row: RowMapping) -> dict[str, object]:
    """Convierte una fila de SQLAlchemy en un diccionario tipado."""
    return dict(row)


def _string_list(value: object) -> list[str]:
    """Normaliza un array de PostgreSQL a una lista de cadenas."""
    if isinstance(value, str):
        return [item.strip() for item in value.strip("{}").split(",") if item.strip()]
    if isinstance(value, list | tuple):
        return [str(item) for item in value]
    return []


def _as_bool(value: object) -> bool:
    """Interpreta banderas de catálogo en texto o booleano."""
    if isinstance(value, bool):
        return value
    return str(value).upper() in {"YES", "TRUE", "T", "1"}


class SchemaCatalogRepository:
    """Lee tablas, columnas, claves e índices desde `pg_catalog`."""

    def __init__(self, session: AsyncSession, settings: Settings) -> None:
        self.session = session
        self.settings = settings

    async def list_tables(self) -> list[TableInfo]:
        """Lista relaciones consultables del esquema configurado."""
        result = await self.session.execute(
            text(
                """
                SELECT c.relname AS name,
                       CASE c.relkind
                           WHEN 'r' THEN 'table'
                           WHEN 'v' THEN 'view'
                           WHEN 'm' THEN 'materialized_view'
                           ELSE 'table'
                       END AS kind
                FROM pg_catalog.pg_class AS c
                JOIN pg_catalog.pg_namespace AS n ON n.oid = c.relnamespace
                WHERE n.nspname = :schema AND c.relkind IN ('r', 'v', 'm')
                  AND NOT c.relispartition
                ORDER BY c.relname
                """
            ),
            {"schema": self.settings.demo_schema},
        )
        return [
            TableInfo(name=str(row["name"]), kind=_kind(row["kind"]))
            for row in (_mapping(item._mapping) for item in result.all())
        ]

    async def list_columns(self, table: str) -> list[ColumnInfo]:
        """Devuelve columnas, nulabilidad, claves y referencias de una tabla."""
        result = await self.session.execute(
            text(
                """
                SELECT k.column_name AS name,
                       k.data_type AS data_type,
                       k.is_nullable AS is_nullable,
                       k.column_default AS column_default,
                       (
                           SELECT array_agg(a.attname ORDER BY u.ordinality)
                           FROM pg_index AS i
                           CROSS JOIN unnest(i.indkey) WITH ORDINALITY AS u(attnum, ordinality)
                           JOIN pg_attribute AS a
                             ON a.attrelid = i.indrelid AND a.attnum = u.attnum
                           WHERE i.indrelid = c.oid AND i.indisprimary
                       ) AS primary_columns,
                       (
                           SELECT ccu.table_name
                           FROM information_schema.table_constraints AS tc
                           JOIN information_schema.key_column_usage AS ccu
                             ON ccu.constraint_name = tc.constraint_name
                            AND ccu.table_schema = tc.table_schema
                           WHERE tc.constraint_type = 'FOREIGN KEY'
                             AND tc.table_schema = k.table_schema
                             AND tc.table_name = k.table_name
                             AND ccu.column_name = k.column_name
                           LIMIT 1
                       ) AS foreign_table
                FROM information_schema.columns AS k
                JOIN pg_class AS c ON c.relname = k.table_name
                JOIN pg_namespace AS n
                  ON n.oid = c.relnamespace AND n.nspname = k.table_schema
                WHERE k.table_schema = :schema AND k.table_name = :table
                ORDER BY k.ordinal_position
                """
            ),
            {"schema": self.settings.demo_schema, "table": table},
        )
        columns: list[ColumnInfo] = []
        for row in (_mapping(item._mapping) for item in result.all()):
            primary = _string_list(row["primary_columns"])
            foreign = row["foreign_table"]
            name = str(row["name"])
            columns.append(
                ColumnInfo(
                    name=name,
                    data_type=str(row["data_type"]),
                    is_nullable=_as_bool(row["is_nullable"]),
                    is_primary_key=name in primary,
                    is_foreign_key=foreign is not None,
                    default=None if row["column_default"] is None else str(row["column_default"]),
                    foreign_table=None if foreign is None else str(foreign),
                )
            )
        return columns

    async def list_keys(self, table: str) -> list[KeyInfo]:
        """Devuelve claves primarias, foráneas y únicas de una tabla."""
        result = await self.session.execute(
            text(
                """
                SELECT con.conname AS name,
                       con.contype AS kind,
                       (
                           SELECT array_agg(a.attname ORDER BY u.ordinality)
                           FROM unnest(con.conkey) WITH ORDINALITY AS u(attnum, ordinality)
                           JOIN pg_attribute AS a
                             ON a.attrelid = con.conrelid AND a.attnum = u.attnum
                       ) AS columns,
                       (
                           SELECT n.nspname || '.' || c.relname
                           FROM pg_class AS c
                           JOIN pg_namespace AS n ON n.oid = c.relnamespace
                           WHERE c.oid = con.confrelid
                       ) AS foreign_table
                FROM pg_constraint AS con
                JOIN pg_class AS c ON c.oid = con.conrelid
                JOIN pg_namespace AS n ON n.oid = c.relnamespace
                WHERE n.nspname = :schema AND c.relname = :table
                  AND con.contype IN ('p', 'f', 'u')
                ORDER BY con.conname
                """
            ),
            {"schema": self.settings.demo_schema, "table": table},
        )
        kinds: dict[str, KeyKind] = {
            "p": "primary_key",
            "f": "foreign_key",
            "u": "unique",
        }
        return [
            KeyInfo(
                name=str(row["name"]),
                kind=kinds.get(str(row["kind"]), "unique"),
                columns=_string_list(row["columns"]),
                foreign_table=(None if row["foreign_table"] is None else str(row["foreign_table"])),
            )
            for row in (_mapping(item._mapping) for item in result.all())
        ]

    async def list_indexes(self, table: str) -> list[IndexInfo]:
        """Devuelve los índices y sus columnas para una tabla."""
        result = await self.session.execute(
            text(
                """
                SELECT i.relname AS name,
                       idx.indisunique AS is_unique,
                       (
                           SELECT array_agg(a.attname ORDER BY u.ordinality)
                           FROM unnest(idx.indkey) WITH ORDINALITY AS u(attnum, ordinality)
                           JOIN pg_attribute AS a
                             ON a.attrelid = idx.indrelid AND a.attnum = u.attnum
                           WHERE u.attnum > 0
                       ) AS columns
                FROM pg_index AS idx
                JOIN pg_class AS i ON i.oid = idx.indexrelid
                JOIN pg_class AS t ON t.oid = idx.indrelid
                JOIN pg_namespace AS n ON n.oid = t.relnamespace
                WHERE n.nspname = :schema AND t.relname = :table
                ORDER BY i.relname
                """
            ),
            {"schema": self.settings.demo_schema, "table": table},
        )
        return [
            IndexInfo(
                name=str(row["name"]),
                columns=_string_list(row["columns"]),
                is_unique=_as_bool(row["is_unique"]),
            )
            for row in (_mapping(item._mapping) for item in result.all())
        ]


def _kind(value: object) -> RelationKind:
    """Convierte el código `relkind` de PostgreSQL en un tipo conocido."""
    if value == "v":
        return "view"
    if value == "m":
        return "materialized_view"
    return "table"
