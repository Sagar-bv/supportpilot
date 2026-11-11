import json
import sys
from pathlib import Path

from dotenv import dotenv_values
from sqlalchemy import create_engine, func, select
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker

API_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(API_ROOT))

from app.models.knowledge_article import KnowledgeArticle
from app.models.rag import RagDocument, RagSource, RagChunk

MANIFEST_PATH = Path(__file__).with_name("retrieval_benchmark_manifest.json")


def main():
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    env = dotenv_values(API_ROOT / ".env")
    database_url = env.get("TEST_DATABASE_URL")

    if not database_url:
        raise RuntimeError("TEST_DATABASE_URL is not configured.")

    database_name = make_url(database_url).database
    if database_name != "supportpilot_test":
        raise RuntimeError(f"Refusing to inspect database {database_name!r}.")

    article_info = {
        item["article_id"]: item
        for item in manifest["articles"]
    }

    engine = create_engine(database_url, pool_pre_ping=True)
    Session = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    try:
        with Session() as db:
            rows = db.execute(
                select(
                    RagDocument.id,
                    RagDocument.tenant_id,
                    RagDocument.external_id,
                    RagDocument.version,
                    RagDocument.status,
                    RagDocument.is_current,
                    KnowledgeArticle.title,
                    func.count(RagChunk.id).label("chunk_count"),
                )
                .join(
                    RagSource,
                    RagSource.id == RagDocument.source_id,
                )
                .join(
                    KnowledgeArticle,
                    KnowledgeArticle.id == RagDocument.external_id.cast(
                        __import__("sqlalchemy").Integer
                    ),
                )
                .outerjoin(
                    RagChunk,
                    RagChunk.document_id == RagDocument.id,
                )
                .where(
                    RagDocument.tenant_id.in_([
                        int(manifest["tenant_a_id"]),
                        int(manifest["tenant_b_id"]),
                    ]),
                    RagSource.source_type == "knowledge_article",
                )
                .group_by(
                    RagDocument.id,
                    RagDocument.tenant_id,
                    RagDocument.external_id,
                    RagDocument.version,
                    RagDocument.status,
                    RagDocument.is_current,
                    KnowledgeArticle.title,
                )
                .order_by(RagDocument.tenant_id, RagDocument.id)
            ).all()

            print(f"Database: {database_name}")
            print(f"RAG documents found: {len(rows)}")

            for row in rows:
                external_id = int(row.external_id)
                label = article_info.get(external_id, {})
                print(
                    f"document_id={row.id} "
                    f"tenant_id={row.tenant_id} "
                    f"article_id={external_id} "
                    f"key={label.get('key', 'unknown')} "
                    f"status={row.status} "
                    f"current={row.is_current} "
                    f"chunks={row.chunk_count} "
                    f"title={row.title}"
                )

            expected_article_ids = set(article_info)
            found_article_ids = {int(row.external_id) for row in rows}

            if found_article_ids != expected_article_ids:
                raise RuntimeError(
                    "The indexed documents do not match the six seeded articles."
                )

            if any(
                row.status != "indexed"
                or not row.is_current
                or row.chunk_count < 1
                for row in rows
            ):
                raise RuntimeError(
                    "At least one benchmark document is not ready for evaluation."
                )

            print("\nVERIFICATION PASSED: all six benchmark documents are indexed.")

    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
