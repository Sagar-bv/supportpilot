
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.db.dependencies import get_db
from app.models.customer import Customer
from app.models.user import User
from app.schemas.customer import CustomerCreate, CustomerResponse

router = APIRouter(prefix="/customers", tags=["Customers"])

READ_CUSTOMER_ROLES = frozenset({"admin", "agent", "viewer"})
CREATE_CUSTOMER_ROLES = frozenset({"admin", "agent"})


def require_customer_reader(user: User) -> None:
    if user.role not in READ_CUSTOMER_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to access customers",
        )


def require_customer_creator(user: User) -> None:
    if user.role not in CREATE_CUSTOMER_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to create customers",
        )


@router.get("", response_model=list[CustomerResponse])
def list_customers(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    require_customer_reader(current_user)

    statement = (
        select(Customer)
        .where(Customer.tenant_id == current_user.tenant_id)
        .order_by(Customer.name.asc(), Customer.id.asc())
    )

    return list(db.scalars(statement).all())


@router.post(
    "",
    response_model=CustomerResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_customer(
    payload: CustomerCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    require_customer_creator(current_user)

    tenant_id = current_user.tenant_id

    existing_customer = db.scalar(
        select(Customer).where(
            Customer.tenant_id == tenant_id,
            func.lower(func.trim(Customer.email)) == payload.email,
        )
    )

    if existing_customer is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A customer with this email already exists in your organization",
        )

    customer = Customer(
        tenant_id=tenant_id,
        name=payload.name,
        email=payload.email,
    )

    db.add(customer)

    try:
        db.commit()
        db.refresh(customer)
    except Exception:
        db.rollback()
        raise

    return customer


@router.get("/{customer_id}", response_model=CustomerResponse)
def get_customer(
    customer_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    require_customer_reader(current_user)

    customer = db.scalar(
        select(Customer).where(
            Customer.id == customer_id,
            Customer.tenant_id == current_user.tenant_id,
        )
    )

    if customer is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Customer not found",
        )

    return customer
