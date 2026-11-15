
import json
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.customer import Customer
from app.models.ticket import Ticket
from app.models.ticket_event import TicketEvent
from app.models.ticket_message import TicketMessage
from app.models.user import User
from app.orchestration.execution_context import ExecutionContext
from app.tools.registry import (
    ToolDefinition,
    ToolPermission,
    ToolRegistry,
)


ALLOWED_STATUSES = frozenset({
    "open",
    "in_progress",
    "pending",
    "resolved",
    "closed",
})

ALLOWED_PRIORITIES = frozenset({
    "low",
    "medium",
    "high",
    "urgent",
})


def _validate_ticket_id(ticket_id: Any) -> int:
    if (
        isinstance(ticket_id, bool)
        or not isinstance(ticket_id, int)
        or ticket_id <= 0
    ):
        raise ValueError("ticket_id must be a positive integer")

    return ticket_id


def _lookup_ticket(
    db: Session,
    context: ExecutionContext,
    arguments: dict[str, Any],
) -> dict[str, Any]:

    if set(arguments) != {"ticket_id"}:
        raise ValueError("Expected only ticket_id")

    ticket_id = _validate_ticket_id(arguments["ticket_id"])

    statement = (
        select(Ticket, Customer, User)
        .join(Customer, Customer.id == Ticket.customer_id)
        .outerjoin(User, User.id == Ticket.assignee_id)
        .where(
            Ticket.id == ticket_id,
            Ticket.tenant_id == context.tenant_id,
            Customer.tenant_id == context.tenant_id,
        )
    )

    row = db.execute(statement).first()

    if row is None:
        return {"found": False, "ticket": None}

    ticket, customer, assignee = row

    return {
        "found": True,
        "ticket": {
            "id": ticket.id,
            "subject": ticket.subject,
            "description": ticket.description,
            "status": ticket.status,
            "priority": ticket.priority,
            "customer": {
                "id": customer.id,
                "name": customer.name,
                "email": customer.email,
            },
            "assignee": (
                {
                    "id": assignee.id,
                    "name": assignee.full_name,
                }
                if assignee is not None
                and assignee.tenant_id == context.tenant_id
                else None
            ),
            "created_at": ticket.created_at.isoformat(),
            "updated_at": ticket.updated_at.isoformat(),
        },
    }


def _get_ticket_messages(
    db: Session,
    context: ExecutionContext,
    arguments: dict[str, Any],
) -> dict[str, Any]:

    if set(arguments) != {"ticket_id"}:
        raise ValueError("Expected only ticket_id")

    ticket_id = _validate_ticket_id(arguments["ticket_id"])

    ticket = db.scalar(
        select(Ticket).where(
            Ticket.id == ticket_id,
            Ticket.tenant_id == context.tenant_id,
        )
    )

    if ticket is None:
        return {
            "found": False,
            "messages": [],
        }

    messages = db.scalars(
        select(TicketMessage)
        .where(TicketMessage.ticket_id == ticket_id)
        .order_by(
            TicketMessage.created_at.asc(),
            TicketMessage.id.asc(),
        )
    ).all()

    return {
        "found": True,
        "ticket_id": ticket_id,
        "messages": [
            {
                "id": message.id,
                "sender_type": message.sender_type,
                "sender_id": message.sender_id,
                "body": message.body,
                "created_at": message.created_at.isoformat(),
            }
            for message in messages
        ],
    }


def _update_ticket(
    db: Session,
    context: ExecutionContext,
    arguments: dict[str, Any],
) -> dict[str, Any]:

    allowed_fields = {
        "ticket_id",
        "status",
        "priority",
        "assignee_id",
    }

    if not isinstance(arguments, dict):
        raise ValueError("Arguments must be a dictionary")

    if set(arguments) - allowed_fields:
        raise ValueError("Unsupported ticket update argument")

    if "ticket_id" not in arguments:
        raise ValueError("ticket_id is required")

    update_fields = set(arguments) - {"ticket_id"}

    if not update_fields:
        raise ValueError("At least one update field is required")

    ticket_id = _validate_ticket_id(arguments["ticket_id"])

    if "status" in arguments:
        status_value = arguments["status"]

        if (
            not isinstance(status_value, str)
            or status_value not in ALLOWED_STATUSES
        ):
            raise ValueError("Invalid ticket status")

    if "priority" in arguments:
        priority_value = arguments["priority"]

        if (
            not isinstance(priority_value, str)
            or priority_value not in ALLOWED_PRIORITIES
        ):
            raise ValueError("Invalid ticket priority")

    if "assignee_id" in arguments:
        assignee_id = arguments["assignee_id"]

        if assignee_id is not None and (
            isinstance(assignee_id, bool)
            or not isinstance(assignee_id, int)
            or assignee_id <= 0
        ):
            raise ValueError(
                "assignee_id must be a positive integer or null"
            )

    ticket = db.scalar(
        select(Ticket).where(
            Ticket.id == ticket_id,
            Ticket.tenant_id == context.tenant_id,
        )
    )

    if ticket is None:
        return {
            "found": False,
            "updated": False,
            "ticket": None,
            "changes": {},
        }

    if "assignee_id" in arguments and arguments["assignee_id"] is not None:
        assignee = db.scalar(
            select(User).where(
                User.id == arguments["assignee_id"],
                User.tenant_id == context.tenant_id,
                User.is_active.is_(True),
            )
        )

        if assignee is None:
            return {
                "found": True,
                "updated": False,
                "error": "Active assignee not found in this tenant",
                "ticket_id": ticket_id,
                "changes": {},
            }

    requested_values = {
        field: arguments[field]
        for field in update_fields
    }

    changes = {}

    for field, new_value in requested_values.items():
        old_value = getattr(ticket, field)

        if old_value == new_value:
            continue

        changes[field] = {
            "before": old_value,
            "after": new_value,
        }

    if not changes:
        return {
            "found": True,
            "updated": False,
            "ticket_id": ticket_id,
            "message": "Ticket already has the requested values",
            "changes": {},
        }

    event_type_by_field = {
        "status": "ticket_status_changed",
        "priority": "ticket_priority_changed",
        "assignee_id": "ticket_assignee_changed",
    }

    try:
        for field, change in changes.items():
            setattr(ticket, field, change["after"])

            event = TicketEvent(
                ticket_id=ticket.id,
                actor_id=context.user_id,
                event_type=event_type_by_field[field],
                details=json.dumps(
                    change,
                    sort_keys=True,
                ),
            )
            db.add(event)

        db.commit()
        db.refresh(ticket)

    except Exception:
        db.rollback()
        raise

    return {
        "found": True,
        "updated": True,
        "ticket": {
            "id": ticket.id,
            "status": ticket.status,
            "priority": ticket.priority,
            "assignee_id": ticket.assignee_id,
            "updated_at": ticket.updated_at.isoformat(),
        },
        "changes": changes,
    }


def register_ticket_tools(
    registry: ToolRegistry,
    db: Session,
) -> None:

    registry.register(
        ToolDefinition(
            name="lookup_ticket",
            description=(
                "Retrieve ticket details, customer information, "
                "assignee and ticket status within the authenticated tenant."
            ),
            permission=ToolPermission.READ_TICKET,
            allowed_agents=frozenset({
                "customer_agent",
                "resolution_agent",
                "escalation_agent",
            }),
            handler=lambda context, arguments: _lookup_ticket(
                db, context, arguments
            ),
        )
    )

    registry.register(
        ToolDefinition(
            name="get_ticket_messages",
            description=(
                "Retrieve chronological conversation messages "
                "for a ticket belonging to the authenticated tenant."
            ),
            permission=ToolPermission.READ_TICKET,
            allowed_agents=frozenset({
                "resolution_agent",
                "escalation_agent",
            }),
            handler=lambda context, arguments: _get_ticket_messages(
                db, context, arguments
            ),
        )
    )

    registry.register(
        ToolDefinition(
            name="update_ticket",
            description=(
                "Update the status, priority or assignee of a ticket "
                "belonging to the authenticated tenant. Every actual "
                "change creates an audit event."
            ),
            permission=ToolPermission.UPDATE_TICKET,
            allowed_agents=frozenset({
                "resolution_agent",
                "escalation_agent",
            }),
            handler=lambda context, arguments: _update_ticket(
                db, context, arguments
            ),
        )
    )
