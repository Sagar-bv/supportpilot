import sys
from pathlib import Path

from dotenv import dotenv_values
from sqlalchemy import create_engine, func, select
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker

API_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(API_ROOT))

from app.models.knowledge_article import KnowledgeArticle
from app.models.rag import RagChunk, RagDocument, RagIngestionJob, RagSource
from app.models.tenant import Tenant

env = dotenv_values(API_ROOT / ".env")
url = env.get("TEST_DATABASE_URL")

if not url or make_url(url).database != "supportpilot_test":
    raise RuntimeError("Refusing to inspect a database other than supportpilot_test.")

engine = create_engine(url, pool_pre_ping=True)
Session = sessionmaker(bind=engine)

try:
    with Session() as db:
        checks = [
            ("Tenants", select(func.count()).select_from(Tenant)),
            ("Knowledge articles", select(func.count()).select_from(KnowledgeArticle)),
            ("RAG sources", select(func.count()).select_from(RagSource)),
            ("RAG documents", select(func.count()).select_from(RagDocument)),
            ("RAG chunks", select(func.count()).select_from(RagChunk)),
            ("RAG ingestion jobs", select(func.count()).select_from(RagIngestionJob)),
        ]

        print("Database: supportpilot_test")
        for label, statement in checks:
            print(f"{label}: {db.scalar(statement)}")

        print("\nPublished articles by tenant:")
        rows = db.execute(
            select(
                KnowledgeArticle.tenant_id,
                func.count(KnowledgeArticle.id),
            )
            .where(KnowledgeArticle.is_published.is_(True))
            .group_by(KnowledgeArticle.tenant_id)
            .order_by(KnowledgeArticle.tenant_id)
        ).all()

        if rows:
            for tenant_id, count in rows:
                print(f"Tenant {tenant_id}: {count}")
        else:
            print("No published articles found.")

finally:
    engine.dispose()
