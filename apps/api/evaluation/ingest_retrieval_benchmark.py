import json
import sys
from pathlib import Path

from dotenv import dotenv_values
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker

API_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(API_ROOT))

from app.services.rag_ingestion import ingest_knowledge_articles

MANIFEST_PATH = Path(__file__).with_name("retrieval_benchmark_manifest.json")


def main():
    if not MANIFEST_PATH.exists():
        raise RuntimeError(
            f"Benchmark manifest not found: {MANIFEST_PATH}. "
            "Run seed_retrieval_benchmark.py first."
        )

    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))

    env = dotenv_values(API_ROOT / ".env")
    database_url = env.get("TEST_DATABASE_URL")

    if not database_url:
        raise RuntimeError("TEST_DATABASE_URL is not configured.")

    database_name = make_url(database_url).database
    if database_name != "supportpilot_test":
        raise RuntimeError(
            f"Refusing to ingest into {database_name!r}; "
            "expected 'supportpilot_test'."
        )

    if manifest.get("database") != "supportpilot_test":
        raise RuntimeError("Manifest database does not match the test database.")

    tenant_ids = sorted({
        int(manifest["tenant_a_id"]),
        int(manifest["tenant_b_id"]),
    })

    engine = create_engine(database_url, pool_pre_ping=True)
    Session = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    try:
        with Session() as db:
            for tenant_id in tenant_ids:
                print(f"\nIngesting published knowledge articles for tenant {tenant_id}...")
                result = ingest_knowledge_articles(db=db, tenant_id=tenant_id)
                print(f"Result: {result}")

        print("\nBenchmark ingestion completed.")
        print(f"Database: {database_name}")
        print(f"Tenants processed: {len(tenant_ids)}")
        print("Only the two benchmark tenant IDs from the manifest were processed.")

    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
