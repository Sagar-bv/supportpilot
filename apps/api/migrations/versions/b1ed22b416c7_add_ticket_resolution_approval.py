
"""add ticket resolution approval

Revision ID: b1ed22b416c7
Revises: c26468176958
Create Date: 2026-10-20 14:14:33.173347
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "b1ed22b416c7"
down_revision: Union[str, Sequence[str], None] = "c26468176958"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "ticket_resolutions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("tenant_id", sa.Integer(), nullable=False),
        sa.Column("ticket_id", sa.Integer(), nullable=False),
        sa.Column("resolution_text", sa.Text(), nullable=False),
        sa.Column(
            "approval_status",
            sa.String(length=20),
            server_default="draft",
            nullable=False,
        ),
        sa.Column("approved_by", sa.Integer(), nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "(approval_status = 'approved' AND approved_by IS NOT NULL "
            "AND approved_at IS NOT NULL) OR "
            "(approval_status != 'approved' AND approved_at IS NULL)",
            name="ck_ticket_resolutions_approval_metadata",
        ),
        sa.CheckConstraint(
            "approval_status IN ('draft', 'approved', 'rejected')",
            name="ck_ticket_resolutions_approval_status",
        ),
        sa.ForeignKeyConstraint(
            ["approved_by"], ["users.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"], ["tenants.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["ticket_id"], ["tickets.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "ticket_id",
            name="uq_ticket_resolutions_ticket",
        ),
    )

    op.create_index(
        op.f("ix_ticket_resolutions_tenant_id"),
        "ticket_resolutions",
        ["tenant_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_ticket_resolutions_ticket_id"),
        "ticket_resolutions",
        ["ticket_id"],
        unique=False,
    )

    # Preserve ix_rag_chunks_content_fts.
    # This migration does not modify existing RAG indexes.


def downgrade() -> None:
    op.drop_index(
        op.f("ix_ticket_resolutions_ticket_id"),
        table_name="ticket_resolutions",
    )
    op.drop_index(
        op.f("ix_ticket_resolutions_tenant_id"),
        table_name="ticket_resolutions",
    )
    op.drop_table("ticket_resolutions")
