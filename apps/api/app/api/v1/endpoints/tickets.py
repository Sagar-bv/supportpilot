
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.db.dependencies import get_db
from app.models.customer import Customer
from app.models.ticket import Ticket
from app.models.ticket_message import TicketMessage
from app.models.user import User
from app.schemas.ticket import TicketCreate, TicketResponse, TicketUpdate
from app.schemas.ticket_message import (
    TicketMessageCreate,
    TicketMessageResponse,
)

router = APIRouter(prefix="/tickets", tags=["Tickets"])

READ_TICKET_ROLES = frozenset({"admin", "agent", "viewer"})
MUTATE_TICKET_ROLES = frozenset({"admin", "agent"})


def require_ticket_reader(user: User) -> None:
    if user.role not in READ_TICKET_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to access tickets",
        )


def require_ticket_mutator(user: User) -> None:
    if user.role not in MUTATE_TICKET_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to modify tickets",
        )


def get_ticket_for_tenant(
    ticket_id: int,
    tenant_id: int,
    db: Session,
) -> Ticket:
    ticket = db.scalar(
        select(Ticket).where(
            Ticket.id == ticket_id,
            Ticket.tenant_id == tenant_id,
        )
    )

    if ticket is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Ticket not found",
        )

    return ticket


@router.get("", response_model=list[TicketResponse])
def list_tickets(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    require_ticket_reader(current_user)

    statement = (
        select(Ticket)
        .where(Ticket.tenant_id == current_user.tenant_id)
        .order_by(Ticket.created_at.desc())
    )
    return list(db.scalars(statement).all())


@router.post(
    "",
    response_model=TicketResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_ticket(
    payload: TicketCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    require_ticket_mutator(current_user)

    tenant_id = current_user.tenant_id

    customer = db.scalar(
        select(Customer).where(
            Customer.id == payload.customer_id,
            Customer.tenant_id == tenant_id,
        )
    )

    if customer is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Customer not found",
        )

    ticket = Ticket(
        tenant_id=tenant_id,
        customer_id=payload.customer_id,
        subject=payload.subject,
        description=payload.description,
        priority=payload.priority,
        status="open",
    )

    db.add(ticket)
    db.commit()
    db.refresh(ticket)
    return ticket


@router.get("/{ticket_id}", response_model=TicketResponse)
def get_ticket(
    ticket_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    require_ticket_reader(current_user)

    return get_ticket_for_tenant(
        ticket_id,
        current_user.tenant_id,
        db,
    )


@router.patch("/{ticket_id}", response_model=TicketResponse)
def update_ticket(
    ticket_id: int,
    payload: TicketUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    require_ticket_mutator(current_user)

    tenant_id = current_user.tenant_id
    ticket = get_ticket_for_tenant(ticket_id, tenant_id, db)

    changes = payload.model_dump(exclude_unset=True)

    # These fields must never be changed through the update endpoint.
    protected_fields = {
        "id",
        "tenant_id",
        "customer_id",
        "created_at",
    }

    if protected_fields.intersection(changes):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Protected ticket fields cannot be changed",
        )

    if "assignee_id" in changes and changes["assignee_id"] is not None:
        assignee = db.scalar(
            select(User).where(
                User.id == changes["assignee_id"],
                User.tenant_id == tenant_id,
                User.is_active.is_(True),
            )
        )

        if assignee is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Active assignee not found",
            )

    try:
        for field, value in changes.items():
            setattr(ticket, field, value)

        db.commit()
        db.refresh(ticket)
    except Exception:
        db.rollback()
        raise

    return ticket


@router.get(
    "/{ticket_id}/messages",
    response_model=list[TicketMessageResponse],
)
def list_ticket_messages(
    ticket_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    require_ticket_reader(current_user)

    get_ticket_for_tenant(
        ticket_id,
        current_user.tenant_id,
        db,
    )

    statement = (
        select(TicketMessage)
        .where(TicketMessage.ticket_id == ticket_id)
        .order_by(
            TicketMessage.created_at.asc(),
            TicketMessage.id.asc(),
        )
    )

    return list(db.scalars(statement).all())


@router.post(
    "/{ticket_id}/messages",
    response_model=TicketMessageResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_ticket_message(
    ticket_id: int,
    payload: TicketMessageCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    require_ticket_mutator(current_user)

    tenant_id = current_user.tenant_id

    ticket = get_ticket_for_tenant(
        ticket_id,
        tenant_id,
        db,
    )

    # Authenticated agents can only write messages as themselves.
    # Customer-authored messages need a separate customer-authentication flow.
    if payload.sender_type != "agent":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only agent messages are allowed on this endpoint",
        )

    if payload.sender_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Agents can only send messages as themselves",
        )

    sender = db.scalar(
        select(User).where(
            User.id == current_user.id,
            User.tenant_id == tenant_id,
            User.is_active.is_(True),
        )
    )

    if sender is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Active agent account required",
        )

    body = payload.body.strip()

    if not body:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Message body cannot be empty",
        )

    message = TicketMessage(
        ticket_id=ticket.id,
        sender_type="agent",
        sender_id=current_user.id,
        body=body,
    )

    db.add(message)

    try:
        db.commit()
        db.refresh(message)
    except Exception:
        db.rollback()
        raise

    return message
