"""add full text search GIN index

Revision ID: c26468176958
Revises: 57fcf7cd6a73
Create Date: 2026-10-20 13:58:41.310270

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'c26468176958'
down_revision: Union[str, Sequence[str], None] = '57fcf7cd6a73'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("""
        CREATE INDEX ix_rag_chunks_content_fts
        ON rag_chunks
        USING gin (to_tsvector('english'::regconfig, content))
    """)


def downgrade() -> None:
    op.execute("""
        DROP INDEX IF EXISTS ix_rag_chunks_content_fts
    """)
