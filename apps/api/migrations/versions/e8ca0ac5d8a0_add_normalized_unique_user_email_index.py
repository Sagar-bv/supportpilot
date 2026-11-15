
"""add normalized unique user email index

Revision ID: e8ca0ac5d8a0
Revises: 943544f0b01f
Create Date: 2026-11-13 18:57:32.843518
"""

from typing import Sequence, Union
import re

from alembic import context, op
import sqlalchemy as sa


revision: str = "e8ca0ac5d8a0"
down_revision: Union[str, Sequence[str], None] = "943544f0b01f"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


INDEX_NAME = "uq_users_email_normalized"
TABLE_NAME = "users"
EXPECTED_EXPRESSION = "lower(trim(bothfromemail))"


def _normalize_expression(expression: str | None) -> str:
    if not expression:
        return ""

    return re.sub(r"\s+", "", expression).lower()


def _get_existing_index(connection):
    return connection.execute(
        sa.text("""
            SELECT
                ns.nspname AS schema_name,
                tbl.relname AS table_name,
                am.amname AS index_method,
                idx.relname AS index_name,
                ix.indisunique AS is_unique,
                ix.indisvalid AS is_valid,
                ix.indisready AS is_ready,
                ix.indpred IS NOT NULL AS is_partial,
                ix.indnatts = ix.indnkeyatts
                    AS has_no_included_columns,
                ix.indnkeyatts AS key_count,
                pg_get_expr(
                    ix.indexprs,
                    ix.indrelid
                ) AS index_expression
            FROM pg_index ix
            JOIN pg_class idx
              ON idx.oid = ix.indexrelid
            JOIN pg_class tbl
              ON tbl.oid = ix.indrelid
            JOIN pg_namespace ns
              ON ns.oid = tbl.relnamespace
            JOIN pg_am am
              ON am.oid = idx.relam
            WHERE ns.nspname = 'public'
              AND tbl.relname = :table_name
              AND idx.relname = :index_name
        """),
        {
            "table_name": TABLE_NAME,
            "index_name": INDEX_NAME,
        },
    ).mappings().one_or_none()


def _verify_existing_index(index) -> None:
    if index is None:
        return

    valid = (
        index["schema_name"] == "public"
        and index["table_name"] == TABLE_NAME
        and index["index_method"] == "btree"
        and index["is_unique"]
        and index["is_valid"]
        and index["is_ready"]
        and not index["is_partial"]
        and index["has_no_included_columns"]
        and index["key_count"] == 1
        and _normalize_expression(index["index_expression"])
        == EXPECTED_EXPRESSION
    )

    if not valid:
        raise RuntimeError(
            f"Index {INDEX_NAME} already exists but does not match "
            "the expected unique btree expression index on "
            "public.users (lower(trim(email))). "
            "Inspect the existing index before proceeding."
        )


def upgrade() -> None:
    """Create or verify the normalized unique email index."""

    if context.is_offline_mode():
        op.execute("""
            CREATE UNIQUE INDEX IF NOT EXISTS
            uq_users_email_normalized
            ON public.users (lower(trim(email)))
        """)
        return

    connection = op.get_bind()
    existing_index = _get_existing_index(connection)

    if existing_index is not None:
        _verify_existing_index(existing_index)
        return

    op.execute("""
        CREATE UNIQUE INDEX uq_users_email_normalized
        ON public.users (lower(trim(email)))
    """)


def downgrade() -> None:
    """Remove the normalized unique email index."""

    if context.is_offline_mode():
        op.execute("""
            DROP INDEX IF EXISTS
            public.uq_users_email_normalized
        """)
        return

    connection = op.get_bind()
    existing_index = _get_existing_index(connection)

    if existing_index is None:
        return

    _verify_existing_index(existing_index)

    op.drop_index(
        INDEX_NAME,
        table_name=TABLE_NAME,
        schema="public",
    )
