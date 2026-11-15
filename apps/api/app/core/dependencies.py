from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.models.tenant import Tenant
from app.core.security import decode_access_token
from app.db.dependencies import get_db
from app.models.user import User


bearer_scheme = HTTPBearer(
    scheme_name="Bearer Authentication",
    description="Enter your JWT access token.",
)


def get_current_user(
    credentials: Annotated[
        HTTPAuthorizationCredentials,
        Depends(bearer_scheme),
    ],
    db: Annotated[Session, Depends(get_db)],
) -> User:

    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired authentication credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )

    try:
        token = credentials.credentials
        payload = decode_access_token(token)

        if not isinstance(payload, dict):
            raise unauthorized

        user_id = int(payload["sub"])
        token_tenant_id = int(payload["tenant_id"])

        if user_id <= 0 or token_tenant_id <= 0:
            raise unauthorized

    except HTTPException:
        raise
    except Exception:
        raise unauthorized from None

    user = db.scalar(
        select(User)
        .join(Tenant, User.tenant_id == Tenant.id)
        .where(
            User.id == user_id,
            User.tenant_id == token_tenant_id,
            User.is_active.is_(True),
            Tenant.is_active.is_(True),
        )
    )

    if user is None:
        raise unauthorized

    return user
