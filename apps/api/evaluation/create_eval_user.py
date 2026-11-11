from getpass import getpass
from urllib.parse import urlparse

from sqlalchemy import select
from app.db.session import SessionLocal, DATABASE_URL
from app.models.tenant import Tenant
from app.models.user import User
from app.core.security import hash_password


EXPECTED_DATABASE = "supportpilot_test"
TENANT_ID = 417


def main():
    parsed = urlparse(DATABASE_URL or "")
    database_name = parsed.path.lstrip("/").split("?")[0]

    if database_name != EXPECTED_DATABASE:
        raise SystemExit(
            f"Safety check failed: expected {EXPECTED_DATABASE}; "
            f"connected configuration names {database_name!r}. No changes made."
        )

    email = input("Evaluation account email: ").strip().lower()
    if not email or "@" not in email:
        raise SystemExit("A valid email is required. No changes made.")

    full_name = "SupportPilot RAG Evaluation"
    password = getpass("Choose a password (minimum 12 characters): ")
    confirm_password = getpass("Confirm password: ")

    if password != confirm_password:
        raise SystemExit("Passwords do not match. No changes made.")

    if len(password) < 12:
        raise SystemExit("Password must contain at least 12 characters. No changes made.")

    db = SessionLocal()

    try:
        tenant = db.get(Tenant, TENANT_ID)
        if tenant is None:
            raise SystemExit("Benchmark tenant 417 was not found. No changes made.")

        existing_user = db.scalar(
            select(User).where(User.email == email)
        )
        if existing_user is not None:
            raise SystemExit(
                "That email already exists. No changes made; choose another email "
                "or inspect the existing account."
            )

        existing_tenant_users = db.scalars(
            select(User).where(User.tenant_id == TENANT_ID)
        ).all()

        if existing_tenant_users:
            raise SystemExit(
                "Tenant 417 now has users. Recheck the tenant before proceeding. "
                "No changes made."
            )

        print("\nAccount to be created:")
        print(f"  Database: {EXPECTED_DATABASE}")
        print(f"  Tenant ID: {TENANT_ID}")
        print(f"  Tenant slug: {tenant.slug}")
        print(f"  Email: {email}")
        print(f"  Role: agent")
        print("  Password: [hidden]")

        approval = input("\nType CREATE to confirm this insert: ").strip()
        if approval != "CREATE":
            print("Cancelled. No changes made.")
            return

        user = User(
            tenant_id=TENANT_ID,
            full_name=full_name,
            email=email,
            role="agent",
            password_hash=hash_password(password),
            is_active=True,
        )

        db.add(user)
        db.commit()
        db.refresh(user)

        print("\nEvaluation account created successfully.")
        print(f"User ID: {user.id}")
        print(f"Tenant ID: {user.tenant_id}")
        print(f"Email: {user.email}")
        print("Password was hashed using the project's existing security utility.")

    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    main()
