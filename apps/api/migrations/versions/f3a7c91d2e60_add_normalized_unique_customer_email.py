
from alembic import context, op
from sqlalchemy import text

revision = "f3a7c91d2e60"
down_revision = "e8ca0ac5d8a0"
branch_labels = None
depends_on = None

INDEX_NAME = "uq_customers_tenant_email_normalized"


def upgrade() -> None:
    # Offline mode generates SQL without executing database queries.
    if not context.is_offline_mode():
        connection = op.get_bind()

        duplicates = connection.execute(
            text("""
                SELECT
                    tenant_id,
                    lower(trim(email)) AS normalized_email,
                    COUNT(*) AS duplicate_count,
                    array_agg(id ORDER BY id) AS customer_ids
                FROM public.customers
                GROUP BY tenant_id, lower(trim(email))
                HAVING COUNT(*) > 1
                LIMIT 10
            """)
        ).fetchall()

        if duplicates:
            raise RuntimeError(
                "Cannot create normalized customer email index. "
                f"Duplicate records found: {duplicates}"
            )

    op.create_index(
        INDEX_NAME,
        "customers",
        [
            "tenant_id",
            text("lower(trim(email))"),
        ],
        unique=True,
        schema="public",
    )


def downgrade() -> None:
    op.drop_index(
        INDEX_NAME,
        table_name="customers",
        schema="public",
    )
