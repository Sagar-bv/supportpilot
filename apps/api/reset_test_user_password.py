
import getpass
import sys

from sqlalchemy import select

from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models.user import User


TEST_EMAIL = "tenant2-test@supportpilot.local"
TEST_TENANT_ID = 2


def main():
    password = getpass.getpass("Create a new Tenant 2 password: ")

    if len(password) < 12:
        print("Password must contain at least 12 characters.")
        sys.exit(1)

    confirmation = getpass.getpass("Confirm the new password: ")

    if password != confirmation:
        print("Passwords do not match.")
        sys.exit(1)

    db = SessionLocal()

    try:
        user = db.scalar(
            select(User).where(User.email == TEST_EMAIL)
        )

        if user is None:
            print("Test user was not found.")
            sys.exit(1)

        if user.tenant_id != TEST_TENANT_ID:
            print("Safety check failed: user is not in Tenant 2.")
            sys.exit(1)

        user.password_hash = hash_password(password)
        db.commit()

        print("Tenant 2 password set successfully.")

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


if __name__ == "__main__":
    main()
