
import os
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker

from app.core.security import create_access_token, hash_password
from app.db.dependencies import get_db
from app.main import app
from app.models import Customer, KnowledgeArticle, Tenant, Ticket, User


@pytest.fixture(scope="session")
def test_database_url():
    from dotenv import load_dotenv

    load_dotenv(".env", override=False)

    url = os.getenv("TEST_DATABASE_URL")
    if not url:
        pytest.fail("TEST_DATABASE_URL is missing from apps/api/.env")

    database_name = make_url(url).database
    if database_name != "supportpilot_test":
        pytest.fail(
            f"Refusing to use unexpected database: {database_name}"
        )

    return url


@pytest.fixture
def test_context(test_database_url):
    engine = create_engine(test_database_url, pool_pre_ping=True)
    TestSession = sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
    )

    db = TestSession()
    suffix = uuid4().hex[:12]
    password_hash_value = hash_password("Test-only-password-123!")

    tenant_a = Tenant(
        name=f"Test Tenant A {suffix}",
        slug=f"test-tenant-a-{suffix}",
    )
    tenant_b = Tenant(
        name=f"Test Tenant B {suffix}",
        slug=f"test-tenant-b-{suffix}",
    )
    db.add_all([tenant_a, tenant_b])
    db.flush()

    agent_a = User(
        tenant_id=tenant_a.id,
        full_name="Test Agent A",
        email=f"agent-a-{suffix}@example.test",
        role="agent",
        password_hash=password_hash_value,
        is_active=True,
    )
    agent_b = User(
        tenant_id=tenant_b.id,
        full_name="Test Agent B",
        email=f"agent-b-{suffix}@example.test",
        role="agent",
        password_hash=password_hash_value,
        is_active=True,
    )
    admin_b = User(
        tenant_id=tenant_b.id,
        full_name="Test Admin B",
        email=f"admin-b-{suffix}@example.test",
        role="admin",
        password_hash=password_hash_value,
        is_active=True,
    )
    db.add_all([agent_a, agent_b, admin_b])
    db.flush()

    customer_a = Customer(
        tenant_id=tenant_a.id,
        name="Test Customer A",
        email=f"customer-a-{suffix}@example.test",
    )
    customer_b = Customer(
        tenant_id=tenant_b.id,
        name="Test Customer B",
        email=f"customer-b-{suffix}@example.test",
    )
    db.add_all([customer_a, customer_b])
    db.flush()

    ticket_a = Ticket(
        tenant_id=tenant_a.id,
        customer_id=customer_a.id,
        assignee_id=agent_a.id,
        subject=f"Tenant A ticket {suffix}",
        description="Synthetic test ticket for tenant isolation.",
        status="open",
        priority="medium",
    )
    ticket_b = Ticket(
        tenant_id=tenant_b.id,
        customer_id=customer_b.id,
        assignee_id=agent_b.id,
        subject=f"Tenant B ticket {suffix}",
        description="Synthetic test ticket for tenant isolation.",
        status="open",
        priority="medium",
    )
    article_a = KnowledgeArticle(
        tenant_id=tenant_a.id,
        title=f"Tenant A article {suffix}",
        content="Synthetic test knowledge article.",
        is_published=True,
    )
    article_b = KnowledgeArticle(
        tenant_id=tenant_b.id,
        title=f"Tenant B article {suffix}",
        content="Synthetic test knowledge article.",
        is_published=True,
    )

    db.add_all([ticket_a, ticket_b, article_a, article_b])
    db.commit()

    context = {
        "tenant_a": tenant_a.id,
        "tenant_b": tenant_b.id,
        "agent_a": agent_a.id,
        "agent_b": agent_b.id,
        "admin_b": admin_b.id,
        "ticket_a": ticket_a.id,
        "ticket_b": ticket_b.id,
        "article_a": article_a.id,
        "article_b": article_b.id,
        "token_a": create_access_token(
            str(agent_a.id), tenant_a.id, "agent"
        ),
        "token_b": create_access_token(
            str(agent_b.id), tenant_b.id, "agent"
        ),
        "token_admin_b": create_access_token(
            str(admin_b.id), tenant_b.id, "admin"
        ),
    }

    db.close()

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

        # Remove only the synthetic records created by this fixture.
        cleanup = TestSession()
        try:
            cleanup.execute(
                Ticket.__table__.delete().where(
                    Ticket.id.in_([context["ticket_a"], context["ticket_b"]])
                )
            )
            cleanup.execute(
                KnowledgeArticle.__table__.delete().where(
                    KnowledgeArticle.id.in_(
                        [context["article_a"], context["article_b"]]
                    )
                )
            )
            cleanup.execute(
                Customer.__table__.delete().where(
                    Customer.tenant_id.in_(
                        [context["tenant_a"], context["tenant_b"]]
                    )
                )
            )
            cleanup.execute(
                User.__table__.delete().where(
                    User.tenant_id.in_(
                        [context["tenant_a"], context["tenant_b"]]
                    )
                )
            )
            cleanup.execute(
                Tenant.__table__.delete().where(
                    Tenant.id.in_(
                        [context["tenant_a"], context["tenant_b"]]
                    )
                )
            )
            cleanup.commit()
        except Exception:
            cleanup.rollback()
            raise
        finally:
            cleanup.close()
            engine.dispose()


@pytest.fixture
def client(test_context):
    test_client, _ = test_context
    return test_client


@pytest.fixture
def data(test_context):
    _, context = test_context
    return context


def auth(token):
    return {"Authorization": f"Bearer {token}"}


def test_users_endpoint_requires_authentication(client):
    assert client.get("/api/v1/users").status_code == 401


def test_tickets_endpoint_requires_authentication(client):
    assert client.get("/api/v1/tickets").status_code == 401


def test_knowledge_base_requires_authentication(client):
    assert client.get("/api/v1/knowledge-base").status_code == 401


def test_health_endpoint_is_public(client):
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_users_list_contains_only_current_tenant(client, data):
    response = client.get(
        "/api/v1/users",
        headers=auth(data["token_b"]),
    )

    assert response.status_code == 200
    tenant_ids = {user["tenant_id"] for user in response.json()}
    assert tenant_ids == {data["tenant_b"]}


def test_tenant_cannot_read_another_tenants_ticket(client, data):
    response = client.get(
        f"/api/v1/tickets/{data['ticket_a']}",
        headers=auth(data["token_b"]),
    )

    assert response.status_code == 404


def test_tenant_cannot_list_another_tenants_ticket(client, data):
    response = client.get(
        "/api/v1/tickets",
        headers=auth(data["token_b"]),
    )

    assert response.status_code == 200
    ticket_ids = {ticket["id"] for ticket in response.json()}
    assert data["ticket_a"] not in ticket_ids
    assert data["ticket_b"] in ticket_ids


def test_tenant_cannot_read_another_tenants_messages(client, data):
    response = client.get(
        f"/api/v1/tickets/{data['ticket_a']}/messages",
        headers=auth(data["token_b"]),
    )

    assert response.status_code == 404


def test_tenant_cannot_post_message_to_another_tenants_ticket(client, data):
    response = client.post(
        f"/api/v1/tickets/{data['ticket_a']}/messages",
        headers=auth(data["token_b"]),
        json={
            "sender_type": "agent",
            "sender_id": data["agent_b"],
            "body": "Synthetic cross-tenant security test",
        },
    )

    assert response.status_code == 404


def test_tenant_cannot_read_another_tenants_article(client, data):
    response = client.get(
        f"/api/v1/knowledge-base/{data['article_a']}",
        headers=auth(data["token_b"]),
    )

    assert response.status_code == 404


def test_agent_cannot_create_knowledge_article(client, data):
    response = client.post(
        "/api/v1/knowledge-base",
        headers=auth(data["token_b"]),
        json={
            "title": "Synthetic unauthorized article",
            "content": "This should not be created by an agent.",
            "is_published": True,
        },
    )

    assert response.status_code == 403


def test_tenant_can_read_its_own_ticket(client, data):
    response = client.get(
        f"/api/v1/tickets/{data['ticket_b']}",
        headers=auth(data["token_b"]),
    )

    assert response.status_code == 200
    assert response.json()["id"] == data["ticket_b"]
    assert response.json()["tenant_id"] == data["tenant_b"]


def test_admin_can_create_knowledge_article_for_own_tenant(client, data):
    response = client.post(
        "/api/v1/knowledge-base",
        headers=auth(data["token_admin_b"]),
        json={
            "title": "Synthetic admin permission test",
            "content": "Created by a test administrator.",
            "is_published": True,
        },
    )

    assert response.status_code == 201
    assert response.json()["tenant_id"] == data["tenant_b"]

    # The fixture cleanup targets known IDs only, so delete this test article.
    article_id = response.json()["id"]
    from app.db.dependencies import get_db
    from sqlalchemy import delete

    # Use the dedicated test database connection for cleanup.
    test_url = os.getenv("TEST_DATABASE_URL")
    assert make_url(test_url).database == "supportpilot_test"
    cleanup_engine = create_engine(test_url, pool_pre_ping=True)
    try:
        with cleanup_engine.begin() as connection:
            connection.execute(
                delete(KnowledgeArticle).where(
                    KnowledgeArticle.id == article_id,
                    KnowledgeArticle.tenant_id == data["tenant_b"],
                )
            )
    finally:
        cleanup_engine.dispose()
