import json
import sys
from pathlib import Path
from uuid import uuid4

from dotenv import dotenv_values
from sqlalchemy import create_engine, select
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker

API_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(API_ROOT))

from app.models.knowledge_article import KnowledgeArticle
from app.models.tenant import Tenant

MANIFEST_PATH = Path(__file__).with_name("retrieval_benchmark_manifest.json")

ARTICLES = [
    {
        "key": "password_reset",
        "title": "How to Reset a Customer Password",
        "content": (
            "Customers who forget their password can use the Forgot Password "
            "link on the sign-in page. They must enter the email address "
            "registered to their account and follow the password reset link "
            "sent by email. The reset link expires for security reasons. "
            "If the email does not arrive, check the spam folder and confirm "
            "that the registered email address was entered correctly. "
            "Support agents must never ask customers to disclose their "
            "existing password."
        ),
    },
    {
        "key": "account_access",
        "title": "Troubleshooting Account Access Problems",
        "content": (
            "When a customer cannot access an account, first confirm the "
            "registered email address and identify the exact sign-in error. "
            "Check whether the account is locked and whether multi-factor "
            "authentication is required. Guide the customer through the "
            "official password reset process when appropriate. Never ask "
            "for passwords or one-time authentication codes. Escalate "
            "suspected account compromise through the approved security "
            "process."
        ),
    },
    {
        "key": "ticket_troubleshooting",
        "title": "Support Ticket Troubleshooting Procedure",
        "content": (
            "When troubleshooting a customer issue, record the symptoms, "
            "the exact error message, the affected feature, and the time "
            "the issue occurred. Reproduce the issue when possible. Review "
            "relevant logs and recent changes, then try one safe diagnostic "
            "step at a time. Record each action and its result in the ticket. "
            "Escalate unresolved issues with the collected evidence and "
            "keep the customer informed."
        ),
    },
    {
        "key": "billing_refunds",
        "title": "Billing and Refund Support",
        "content": (
            "For billing questions, verify the relevant invoice and "
            "transaction status using approved support tools. Explain "
            "applicable refund eligibility and processing timelines. "
            "Do not promise a refund before checking the applicable policy. "
            "Escalate disputed transactions to the billing team."
        ),
    },
    {
        "key": "mfa_setup",
        "title": "Setting Up Multi-Factor Authentication",
        "content": (
            "Customers can enable multi-factor authentication from their "
            "account security settings. Follow the approved setup flow and "
            "store recovery codes securely. Support agents must never ask "
            "customers to reveal one-time codes or recovery codes. If a "
            "customer loses access to their authentication device, follow "
            "the identity verification and account recovery procedure."
        ),
    },
    {
        "key": "tenant_b_private",
        "title": "Tenant B Private Password Recovery Procedure",
        "content": (
            "This synthetic article belongs exclusively to the second "
            "benchmark tenant. It describes that tenant's private password "
            "recovery workflow and must never be retrieved for the first "
            "tenant. Tenant isolation must be enforced for every search."
        ),
    },
]


def main():
    if MANIFEST_PATH.exists():
        raise RuntimeError(
            f"Manifest already exists: {MANIFEST_PATH}. "
            "Inspect it before deciding whether to reuse or remove it."
        )

    env = dotenv_values(API_ROOT / ".env")
    database_url = env.get("TEST_DATABASE_URL")

    if not database_url:
        raise RuntimeError("TEST_DATABASE_URL is not configured.")

    database_name = make_url(database_url).database
    if database_name != "supportpilot_test":
        raise RuntimeError(
            f"Refusing to seed database {database_name!r}; "
            "expected 'supportpilot_test'."
        )

    engine = create_engine(database_url, pool_pre_ping=True)
    Session = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    suffix = uuid4().hex[:12]

    tenant_a = Tenant(
        name=f"RAG Benchmark A {suffix}",
        slug=f"rag-benchmark-a-{suffix}",
        is_active=True,
    )
    tenant_b = Tenant(
        name=f"RAG Benchmark B {suffix}",
        slug=f"rag-benchmark-b-{suffix}",
        is_active=True,
    )

    try:
        with Session() as db:
            try:
                db.add_all([tenant_a, tenant_b])
                db.flush()

                article_records = []
                for item in ARTICLES:
                    tenant_id = (
                        tenant_b.id
                        if item["key"] == "tenant_b_private"
                        else tenant_a.id
                    )

                    article = KnowledgeArticle(
                        tenant_id=tenant_id,
                        title=item["title"],
                        content=item["content"],
                        is_published=True,
                    )
                    db.add(article)
                    article_records.append((item["key"], article, tenant_id))

                db.flush()

                manifest = {
                    "database": "supportpilot_test",
                    "tenant_a_id": tenant_a.id,
                    "tenant_b_id": tenant_b.id,
                    "tenants": [
                        {"id": tenant_a.id, "slug": tenant_a.slug},
                        {"id": tenant_b.id, "slug": tenant_b.slug},
                    ],
                    "articles": [
                        {
                            "key": key,
                            "article_id": article.id,
                            "tenant_id": tenant_id,
                            "title": article.title,
                        }
                        for key, article, tenant_id in article_records
                    ],
                }

                db.commit()

                MANIFEST_PATH.write_text(
                    json.dumps(manifest, indent=2),
                    encoding="utf-8",
                )

                print("Benchmark seed completed.")
                print(f"Database: {database_name}")
                print(f"Tenant A ID: {tenant_a.id}")
                print(f"Tenant B ID: {tenant_b.id}")
                print(f"Articles created: {len(article_records)}")
                print(f"Manifest: {MANIFEST_PATH}")

                for item in manifest["articles"]:
                    print(
                        f"  article_id={item['article_id']} "
                        f"tenant_id={item['tenant_id']} "
                        f"key={item['key']} "
                        f"title={item['title']}"
                    )

            except Exception:
                db.rollback()
                raise

    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
