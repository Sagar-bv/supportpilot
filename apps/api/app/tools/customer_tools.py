from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.customer import Customer
from app.orchestration.execution_context import ExecutionContext
from app.tools.registry import (
    ToolDefinition,
    ToolPermission,
    ToolRegistry,
)


def _lookup_customer(
    db: Session,
    context: ExecutionContext,
    arguments: dict[str, Any],
) -> dict[str, Any]:
    """
    Retrieve one customer belonging to the authenticated tenant.
    """

    if set(arguments) != {"customer_id"}:
        raise ValueError("Expected only customer_id")

    customer_id = arguments["customer_id"]

    if (
        isinstance(customer_id, bool)
        or not isinstance(customer_id, int)
        or customer_id <= 0
    ):
        raise ValueError("customer_id must be a positive integer")

    statement = select(Customer).where(
        Customer.id == customer_id,
        Customer.tenant_id == context.tenant_id,
    )

    customer = db.scalar(statement)

    if customer is None:
        return {"found": False, "customer": None}

    return {
        "found": True,
        "customer": {
            "id": customer.id,
            "name": customer.name,
            "email": customer.email,
            "created_at": customer.created_at.isoformat(),
        },
    }


def register_customer_tools(
    registry: ToolRegistry,
    db: Session,
) -> None:
    """
    Register customer tools using the current request's DB session.

    Do not use a global registry that captures a long-lived DB session.
    """

    registry.register(
        ToolDefinition(
            name="lookup_customer",
            description=(
                "Retrieve a customer's name and email using their customer ID. "
                "Only customers belonging to the authenticated tenant are visible."
            ),
            permission=ToolPermission.READ_CUSTOMER,
            allowed_agents=frozenset({"customer_agent"}),
            handler=lambda context, arguments: _lookup_customer(
                db,
                context,
                arguments,
            ),
        )
    )
