
"""add rag document current version constraint

Revision ID: 943544f0b01f
Revises: c5ae2eeb608f
Create Date: 2026-11-12 22:43:17.430603
"""

from typing import Sequence, Union
import re

from alembic import context, op
import sqlalchemy as sa


revision: str = "943544f0b01f"
down_revision: Union[str, Sequence[str], None] = "c5ae2eeb608f"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


INDEX_NAME = "uq_rag_document_one_current"
TABLE_NAME = "rag_documents"
EXPECTED_COLUMNS = ["source_id", "external_id"]
EXPECTED_PREDICATE = "is_currentistrue"


def _normalize_predicate(predicate: str | None) -> str:
    if not predicate:
        return ""

    return re.sub(r"[\s()]", "", predicate).lower()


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
                ix.indnatts = ix.indnkeyatts AS has_no_included_columns,
                ARRAY(
                    SELECT att.attname
                    FROM unnest(ix.indkey)
                        WITH ORDINALITY AS key(attnum, ord)
                    JOIN pg_attribute att
                      ON att.attrelid = tbl.oid
                     AND att.attnum = key.attnum
                    WHERE key.ord <= ix.indnkeyatts
                    ORDER BY key.ord
                ) AS columns,
                pg_get_expr(ix.indpred, ix.indrelid) AS predicate
            FROM pg_index ix
            JOIN pg_class idx ON idx.oid = ix.indexrelid
            JOIN pg_class tbl ON tbl.oid = ix.indrelid
            JOIN pg_namespace ns ON ns.oid = idx.relnamespace
            JOIN pg_am am ON am.oid = idx.relam
            WHERE ns.nspname = 'public'
              AND idx.relname = :index_name
        """),
        {"index_name": INDEX_NAME},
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
        and index["is_partial"]
        and index["has_no_included_columns"]
        and list(index["columns"]) == EXPECTED_COLUMNS
        and _normalize_predicate(index["predicate"])
        == EXPECTED_PREDICATE
    )

    if not valid:
        raise RuntimeError(
            f"Index {INDEX_NAME} already exists but does not match "
            "the expected unique partial index on "
            "public.rag_documents (source_id, external_id) "
            "WHERE is_current IS TRUE. Inspect the existing index "
            "before proceeding."
        )


def upgrade() -> None:
    """Create or verify the one-current-document-per-article index."""

    # Offline mode generates SQL without connecting to PostgreSQL.
    if context.is_offline_mode():
        op.execute("""
            CREATE UNIQUE INDEX IF NOT EXISTS
            uq_rag_document_one_current
            ON public.rag_documents (source_id, external_id)
            WHERE is_current IS TRUE
        """)
        return

    connection = op.get_bind()
    existing_index = _get_existing_index(connection)

    if existing_index is not None:
        _verify_existing_index(existing_index)
        return

    op.create_index(
        INDEX_NAME,
        TABLE_NAME,
        ["source_id", "external_id"],
        unique=True,
        schema="public",
        postgresql_where=sa.text("is_current IS TRUE"),
    )


def downgrade() -> None:
    """Remove the current-document uniqueness index."""

    if context.is_offline_mode():
        op.execute("""
            DROP INDEX IF EXISTS
            public.uq_rag_document_one_current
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
