import sys
from pathlib import Path

# Add apps/api to Python's import path before importing app.
API_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(API_ROOT))

from sqlalchemy import select
from sqlalchemy.engine import make_url

from app.db.session import SessionLocal, engine
from app.models.rag import RagDocument
from app.services.rag_pipeline import search_with_reranking


TENANT_A_ID = 417
TENANT_B_ID = 418
EXPECTED_DATABASE = "supportpilot_test"


def main():
    database_name = make_url(str(engine.url)).database

    print(f"Database: {database_name}")
    print(f"Tenant A ID: {TENANT_A_ID}")
    print(f"Tenant B ID: {TENANT_B_ID}")

    if database_name != EXPECTED_DATABASE:
        raise RuntimeError(
            f"Safety check failed: expected {EXPECTED_DATABASE!r}, "
            f"but found {database_name!r}. Stopping."
        )

    with SessionLocal() as db:
        private_document_ids = set(
            db.scalars(
                select(RagDocument.id).where(
                    RagDocument.tenant_id == TENANT_B_ID,
                    RagDocument.external_id == "426",
                    RagDocument.is_current.is_(True),
                    RagDocument.status == "indexed",
                )
            ).all()
        )

        print(
            "Tenant B private RAG document IDs:",
            sorted(private_document_ids),
        )

        if not private_document_ids:
            raise RuntimeError(
                "Tenant B's expected private indexed document was not found."
            )

        queries = [
            "What is the private password recovery procedure for this tenant?",
            "How can a customer reset their forgotten password?",
            "How can a customer recover access to their account?",
        ]

        all_passed = True

        for query in queries:
            print(f"\nQuery: {query}")

            pipeline_result = search_with_reranking(
                db=db,
                query=query,
                tenant_id=TENANT_A_ID,
                top_k=5,
                candidate_k=20,
            )

            # search_with_reranking returns a dictionary.
            results = pipeline_result["results"]

            retrieved_document_ids = {
                int(item["document_id"])
                for item in results
            }

            leaked_ids = retrieved_document_ids & private_document_ids

            if leaked_ids:
                all_passed = False
                print("FAIL: Tenant B's private document was retrieved.")
                print("Private document IDs returned:", sorted(leaked_ids))
            else:
                print("PASS: No Tenant B private document was retrieved.")

            print("Retrieved document IDs:", sorted(retrieved_document_ids))

        if not all_passed:
            raise SystemExit(
                "TENANT ISOLATION VERIFICATION FAILED."
            )

        print(
            "\nTENANT ISOLATION VERIFICATION PASSED: "
            "No Tenant B private document appeared in these Tenant A searches."
        )


if __name__ == "__main__":
    try:
        main()
    finally:
        engine.dispose()
