
"""add kafka processed events

Revision ID: 9e8644ece373
Revises: 2a521dafe86b
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "9e8644ece373"
down_revision: Union[str, Sequence[str], None] = "2a521dafe86b"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create the Kafka processed events table."""

    op.create_table(
        "kafka_processed_events",
        sa.Column("event_id", sa.Uuid(), nullable=False),
        sa.Column("tenant_id", sa.Integer(), nullable=False),
        sa.Column("event_type", sa.String(length=100), nullable=False),
        sa.Column("aggregate_id", sa.String(length=255), nullable=False),
        sa.Column(
            "processed_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"],
            ["tenants.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("event_id"),
    )

    op.create_index(
        "ix_kafka_processed_events_tenant_id",
        "kafka_processed_events",
        ["tenant_id"],
        unique=False,
    )


def downgrade() -> None:
    """Drop the Kafka processed events table."""

    op.drop_index(
        "ix_kafka_processed_events_tenant_id",
        table_name="kafka_processed_events",
    )

    op.drop_table("kafka_processed_events")
