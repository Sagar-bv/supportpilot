import logging
import re
import secrets

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.core.security import (
    create_access_token,
    hash_password,
    verify_password,
)
from app.db.dependencies import get_db
from app.models.tenant import Tenant
from app.models.user import User
from app.schemas.auth import (
    AuthenticatedUserResponse,
    LoginRequest,
    RegisterRequest,
    TokenResponse,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])

ACCESS_TOKEN_MINUTES = 30

logger = logging.getLogger("supportpilot.auth")


def generate_tenant_slug(db: Session, organization_name: str) -> str:
    """Generate a unique URL-friendly organization slug."""

    base_slug = re.sub(
        r"[^a-z0-9]+",
        "-",
        organization_name.lower(),
    ).strip("-")

    if not base_slug:
        base_slug = "organization"

    base_slug = base_slug[:85].rstrip("-")

    while True:
        slug = f"{base_slug}-{secrets.token_hex(4)}"

        existing_tenant = db.scalar(
            select(Tenant.id).where(Tenant.slug == slug)
        )

        if existing_tenant is None:
            return slug


def authenticate_user(db: Session, email: str, password: str) -> User:
    normalized_email = email.strip().lower()

    user = db.scalar(
        select(User).where(User.email == normalized_email)
    )

    if user is None or not verify_password(password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is inactive",
        )

    if not user.tenant.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Organization is inactive",
        )

    return user


def issue_token(user: User) -> TokenResponse:
    token = create_access_token(
        subject=str(user.id),
        tenant_id=user.tenant_id,
        role=user.role,
    )

    return TokenResponse(
        access_token=token,
        token_type="bearer",
        expires_in=ACCESS_TOKEN_MINUTES * 60,
    )


@router.post(
    "/register",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
)
def register(
    request: RegisterRequest,
    db: Session = Depends(get_db),
):
    email = request.email.strip().lower()

    # Prevent duplicate accounts across organizations.
    existing_user = db.scalar(
        select(User.id).where(User.email == email)
    )

    if existing_user is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    try:
        # Create the organization.
        tenant = Tenant(
            name=request.organization_name,
            slug=generate_tenant_slug(
                db,
                request.organization_name,
            ),
            is_active=True,
        )

        db.add(tenant)
        db.flush()

        # Create the first organization administrator.
        user = User(
            tenant_id=tenant.id,
            full_name=request.full_name,
            email=email,
            role="admin",
            password_hash=hash_password(request.password),
            is_active=True,
        )

        db.add(user)
        db.flush()

        # Save organization and administrator together.
        db.commit()
        db.refresh(user)

        logger.info(
            "Organization registered successfully: tenant_id=%s user_id=%s",
            tenant.id,
            user.id,
        )

        return issue_token(user)

    except IntegrityError:
        db.rollback()

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Registration could not be completed. Please try again.",
        )

    except Exception:
        db.rollback()
        logger.exception("Organization registration failed")

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Registration failed. Please try again later.",
        )


@router.post("/login", response_model=TokenResponse)
def login(
    request: LoginRequest,
    db: Session = Depends(get_db),
):
    authenticated_user = authenticate_user(
        db,
        request.email,
        request.password,
    )

    logger.info(
        "Successful login for user_id=%s",
        authenticated_user.id,
    )

    return issue_token(authenticated_user)


@router.get("/me", response_model=AuthenticatedUserResponse)
def get_me(
    current_user: User = Depends(get_current_user),
):
    return AuthenticatedUserResponse(
        id=current_user.id,
        tenant_id=current_user.tenant_id,
        full_name=current_user.full_name,
        email=current_user.email,
        role=current_user.role,
    )
