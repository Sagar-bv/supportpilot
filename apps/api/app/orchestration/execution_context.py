from dataclasses import dataclass, field
from uuid import UUID, uuid4


@dataclass(frozen=True, slots=True)
class ExecutionContext:
    """
    Trusted execution context created by the authenticated API layer.
    """

    user_id: int
    tenant_id: int
    user_role: str
    ticket_id: int | None = None
    customer_id: int | None = None
    request_id: UUID = field(default_factory=uuid4)

    def __post_init__(self) -> None:
        if self.user_id <= 0:
            raise ValueError("user_id must be positive")

        if self.tenant_id <= 0:
            raise ValueError("tenant_id must be positive")

        if not self.user_role or not self.user_role.strip():
            raise ValueError("user_role cannot be empty")

        if self.ticket_id is not None and self.ticket_id <= 0:
            raise ValueError("ticket_id must be positive")

        if self.customer_id is not None and self.customer_id <= 0:
            raise ValueError("customer_id must be positive")

    @classmethod
    def from_user(
        cls,
        user,
        ticket_id: int | None = None,
        customer_id: int | None = None,
    ) -> "ExecutionContext":
        """
        Build context from the authenticated database User object.
        """

        return cls(
            user_id=user.id,
            tenant_id=user.tenant_id,
            user_role=user.role,
            ticket_id=ticket_id,
            customer_id=customer_id,
        )

    @classmethod
    def create(
        cls,
        user_id: int,
        tenant_id: int,
        user_role: str,
        ticket_id: int | None = None,
        customer_id: int | None = None,
    ) -> "ExecutionContext":
        """
        Create a context with a fresh request identifier.
        """

        return cls(
            user_id=user_id,
            tenant_id=tenant_id,
            user_role=user_role,
            ticket_id=ticket_id,
            customer_id=customer_id,
        )
