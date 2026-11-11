import os
import sys
from pathlib import Path

from dotenv import dotenv_values
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker

API_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(API_ROOT))

from app.models.knowledge_article import KnowledgeArticle
from app.models.rag import RagChunk, RagDocument, RagSource


def main():
    env = dotenv_values(API_ROOT / ".env")
    database_url = env.get("TEST_DATABASE_URL")

    if not database_url:
        raise RuntimeError("TEST_DATABASE_URL is not configured.")

    database_name = make_url(database_url).database

    if database_name != "supportpilot_test":
        raise RuntimeError(
            f"Safety check failed. Expected supportpilot_test, "
            f"got {database_name!r}."
        )

    engine = create_engine(database_url, pool_pre_ping=True)
    Session = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    try:
        with Session() as db:
            db.execute(text("SET TRANSACTION READ ONLY"))

            print("=" * 75)
            print("SUPPORTPILOT RAG DATA INSPECTION")
            print(f"Database: {database_name}")
            print("=" * 75)

            articles = db.scalars(
                select(KnowledgeArticle).order_by(
                    KnowledgeArticle.tenant_id,
                    KnowledgeArticle.id,
                )
            ).all()

            if not articles:
                print("\nNo knowledge articles found in the test database.")

            for article in articles:
                print("\n" + "-" * 75)
                print(f"Article ID: {article.id}")
                print(f"Tenant ID: {article.tenant_id}")
                print(f"Published: {article.is_published}")
                print(f"Title: {article.title}")

                documents = db.execute(
                    select(
                        RagDocument.id,
                        RagDocument.external_id,
                        RagDocument.version,
                        RagDocument.status,
                        RagDocument.is_current,
                        RagSource.is_active,
                        func.count(RagChunk.id).label("chunk_count"),
                        func.count(RagChunk.embedding).label("embedded_chunk_count"),
                    )
                    .join(
                        RagSource,
                        RagSource.id == RagDocument.source_id,
                    )
                    .outerjoin(
                        RagChunk,
                        RagChunk.document_id == RagDocument.id,
                    )
                    .where(
                        RagDocument.tenant_id == article.tenant_id,
                        RagDocument.external_id == str(article.id),
                        RagSource.source_type == "knowledge_article",
                    )
                    .group_by(
                        RagDocument.id,
                        RagDocument.external_id,
                        RagDocument.version,
                        RagDocument.status,
                        RagDocument.is_current,
                        RagSource.is_active,
                    )
                    .order_by(RagDocument.version.desc())
                ).all()

                if not documents:
                    print("RAG documents: NONE")
                    continue

                print("RAG documents:")

                for doc in documents:
                    print(
                        f"  document_id={doc.id}, "
                        f"external_article_id={doc.external_id}, "
                        f"version={doc.version}, "
                        f"status={doc.status}, "
                        f"current={doc.is_current}, "
                        f"source_active={doc.is_active}, "
                        f"chunks={doc.chunk_count}, "
                        f"embedded_chunks={doc.embedded_chunk_count}"
                    )

            print("\n" + "=" * 75)
            print("INSPECTION COMPLETE — NO DATA WAS MODIFIED")
            print("=" * 75)

    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
