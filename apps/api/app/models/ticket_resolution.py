from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


class TicketResolution(Base):
    __tablename__ = "ticket_resolutions"

    __table_args__ = (
        UniqueConstraint("ticket_id", name="uq_ticket_resolutions_ticket"),
        CheckConstraint(
            "approval_status IN ('draft', 'approved', 'rejected')",
            name="ck_ticket_resolutions_approval_status",
        ),
        CheckConstraint(
            "(approval_status = 'approved' AND approved_by IS NOT NULL "
            "AND approved_at IS NOT NULL) OR "
            "(approval_status != 'approved' AND approved_at IS NULL)",
            name="ck_ticket_resolutions_approval_metadata",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    tenant_id: Mapped[int] = mapped_column(
        ForeignKey("tenants.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    ticket_id: Mapped[int] = mapped_column(
        ForeignKey("tickets.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    resolution_text: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    approval_status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="draft",
        server_default="draft",
    )

    approved_by: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    approved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    ticket = relationship("Ticket")
    approver = relationship("User", foreign_keys=[approved_by])
