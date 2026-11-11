from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.db.dependencies import get_db
from app.models.user import User

router = APIRouter(prefix="/users", tags=["Users"])


@router.get("")
def list_users(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    statement = (
        select(User)
        .where(
            User.tenant_id == current_user.tenant_id,
            User.is_active.is_(True),
        )
        .order_by(User.full_name.asc())
    )

    users = db.scalars(statement).all()

    return [
        {
            "id": user.id,
            "tenant_id": user.tenant_id,
            "full_name": user.full_name,
            "email": user.email,
            "role": user.role,
            "is_active": user.is_active,
        }
        for user in users
    ]
