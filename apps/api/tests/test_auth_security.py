
from datetime import datetime, timedelta, timezone

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.core.security import JWT_ALGORITHM, _get_jwt_secret, create_access_token
from app.db.dependencies import get_db
from app.main import app
from app.models import Tenant, User


@pytest.fixture
def auth_test_context():
    from dotenv import load_dotenv
    import os
    from sqlalchemy.engine import make_url

    load_dotenv(".env", override=False)
    database_url = os.getenv("TEST_DATABASE_URL")

    if not database_url:
        pytest.fail("TEST_DATABASE_URL is missing")

    if make_url(database_url).database != "supportpilot_test":
        pytest.fail("Refusing to run auth tests against a non-test database")

    engine = create_engine(database_url, pool_pre_ping=True)
    TestSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    db = TestSession()

    tenant = Tenant(
        name="JWT Security Test Tenant",
        slug=f"jwt-security-{__import__('uuid').uuid4().hex[:12]}",
    )
    db.add(tenant)
    db.flush()

    user = User(
        tenant_id=tenant.id,
        full_name="JWT Security Test Agent",
        email=f"jwt-{__import__('uuid').uuid4().hex[:12]}@example.test",
        role="agent",
        password_hash="not-used-in-these-tests",
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(tenant)
    db.refresh(user)

    context = {"tenant_id": tenant.id, "user_id": user.id}

    def override_get_db():
        session = TestSession()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db

    try:
        with TestClient(app) as client:
            yield client, context
    finally:
        app.dependency_overrides.pop(get_db, None)

        cleanup = TestSession()
        try:
            cleanup.execute(
                User.__table__.delete().where(User.id == context["user_id"])
            )
            cleanup.execute(
                Tenant.__table__.delete().where(
                    Tenant.id == context["tenant_id"])
            )
            cleanup.commit()
        except Exception:
            cleanup.rollback()
            raise
        finally:
            cleanup.close()
            db.close()
            engine.dispose()


def test_valid_jwt_is_accepted(auth_test_context):
    client, data = auth_test_context
    token = create_access_token(
        subject=str(data["user_id"]),
        tenant_id=data["tenant_id"],
        role="agent",
    )

    response = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    assert response.json()["id"] == data["user_id"]


def test_tampered_jwt_is_rejected(auth_test_context):
    client, data = auth_test_context
    token = create_access_token(
        subject=str(data["user_id"]),
        tenant_id=data["tenant_id"],
        role="agent",
    )

    parts = token.split(".")
    assert len(parts) == 3
    parts[1] = ("A" if parts[1][0] != "A" else "B") + parts[1][1:]
    tampered_token = ".".join(parts)

    response = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {tampered_token}"},
    )

    assert response.status_code == 401


def test_expired_jwt_is_rejected(auth_test_context):
    client, data = auth_test_context
    now = datetime.now(timezone.utc)

    token = jwt.encode(
        {
            "sub": str(data["user_id"]),
            "tenant_id": data["tenant_id"],
            "role": "agent",
            "iat": now - timedelta(minutes=10),
            "exp": now - timedelta(minutes=5),
        },
        _get_jwt_secret(),
        algorithm=JWT_ALGORITHM,
    )

    response = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 401


def test_nonexistent_user_in_signed_token_is_rejected(auth_test_context):
    client, data = auth_test_context
    token = create_access_token(
        subject="2147483000",
        tenant_id=data["tenant_id"],
        role="agent",
    )

    response = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 401


def test_user_tenant_claim_mismatch_is_rejected(auth_test_context):
    client, data = auth_test_context
    token = create_access_token(
        subject=str(data["user_id"]),
        tenant_id=data["tenant_id"] + 100000,
        role="agent",
    )

    response = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 401


def test_inactive_user_is_rejected(auth_test_context):
    client, data = auth_test_context
    from dotenv import load_dotenv
    import os
    from sqlalchemy.engine import make_url

    load_dotenv(".env", override=False)
    database_url = os.environ["TEST_DATABASE_URL"]
    assert make_url(database_url).database == "supportpilot_test"

    engine = create_engine(database_url, pool_pre_ping=True)
    TestSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    session = TestSession()
    try:
        user = session.scalar(
            select(User).where(User.id == data["user_id"])
        )
        assert user is not None
        user.is_active = False
        session.commit()
    finally:
        session.close()
        engine.dispose()

    token = create_access_token(
        subject=str(data["user_id"]),
        tenant_id=data["tenant_id"],
        role="agent",
    )

    response = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 401


def test_inactive_tenant_is_rejected(auth_test_context):
    client, data = auth_test_context

    from dotenv import load_dotenv
    import os
    from sqlalchemy import create_engine, select
    from sqlalchemy.orm import sessionmaker
    from sqlalchemy.engine import make_url

    load_dotenv(".env", override=False)
    database_url = os.environ["TEST_DATABASE_URL"]
    assert make_url(database_url).database == "supportpilot_test"

    engine = create_engine(database_url, pool_pre_ping=True)
    TestSession = sessionmaker(bind=engine)

    session = TestSession()
    try:
        tenant = session.scalar(
            select(Tenant).where(Tenant.id == data["tenant_id"])
        )
        assert tenant is not None

        tenant.is_active = False
        session.commit()
    finally:
        session.close()
        engine.dispose()

    token = create_access_token(
        subject=str(data["user_id"]),
        tenant_id=data["tenant_id"],
        role="agent",
    )

    response = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 401
