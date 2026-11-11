
import getpass
import sys

from sqlalchemy import select

from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models.tenant import Tenant
from app.models.user import User


def main() -> None:
    email = "tenant2-test@supportpilot.local"
    tenant_id = 2

    password = getpass.getpass(
        "Enter a test password (minimum 12 characters): "
    )

    if len(password) < 12:
        print("Password must contain at least 12 characters.")
        sys.exit(1)

    db = SessionLocal()

    try:
        tenant = db.scalar(
            select(Tenant).where(
                Tenant.id == tenant_id,
                Tenant.is_active.is_(True),
            )
        )

        if tenant is None:
            print(f"Active tenant {tenant_id} was not found.")
            sys.exit(1)

        existing_user = db.scalar(
            select(User).where(User.email == email)
        )

        if existing_user:
            print(
                f"User {email} already exists "
                f"under tenant {existing_user.tenant_id}."
            )
            return

        user = User(
            tenant_id=tenant_id,
            full_name="Tenant 2 Isolation Test",
            email=email,
            role="agent",
            password_hash=hash_password(password),
            is_active=True,
        )

        db.add(user)
        db.commit()
        db.refresh(user)

        print("Test user created successfully.")
        print(f"User ID: {user.id}")
        print(f"Tenant ID: {user.tenant_id}")
        print(f"Email: {user.email}")
        print("Password: not displayed")

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


if __name__ == "__main__":
    main()
