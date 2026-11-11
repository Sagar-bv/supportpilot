from app.services.rag_retrieval import hybrid_search
from app.services.rag_pipeline import search_with_reranking
from app.models.rag import RagDocument
import json
import math
import sys
from datetime import datetime, timezone
from pathlib import Path

from dotenv import dotenv_values
from sqlalchemy import create_engine, select
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker


# ---------------------------------------------------------
# PROJECT PATHS
# ---------------------------------------------------------

API_ROOT = Path(__file__).resolve().parents[1]

if str(API_ROOT) not in sys.path:
    sys.path.insert(0, str(API_ROOT))


EVALUATION_DIR = Path(__file__).resolve().parent

DATASET_PATH = EVALUATION_DIR / "retrieval_dataset.json"
MANIFEST_PATH = EVALUATION_DIR / "retrieval_benchmark_manifest.json"
RESULTS_PATH = EVALUATION_DIR / "retrieval_evaluation_results.json"

EXPECTED_DATABASE = "supportpilot_test"

K_VALUES = [1, 3, 5]
CANDIDATE_K = 20

ISOLATION_CASE_IDS = {
    "tenant_isolation",
    "tenant_b_isolation",
}


# ---------------------------------------------------------
# RETRIEVAL METRICS
# ---------------------------------------------------------

def precision_at_k(results, relevant_ids, k):
    if k <= 0:
        raise ValueError("k must be positive")

    retrieved_ids = [
        int(item["document_id"])
        for item in results[:k]
    ]

    hits = sum(
        document_id in relevant_ids
        for document_id in retrieved_ids
    )

    return hits / k


def recall_at_k(results, relevant_ids, k):
    if k <= 0:
        raise ValueError("k must be positive")

    if not relevant_ids:
        return None

    retrieved_ids = [
        int(item["document_id"])
        for item in results[:k]
    ]

    hits = sum(
        document_id in relevant_ids
        for document_id in retrieved_ids
    )

    return hits / len(relevant_ids)


def hit_rate_at_k(results, relevant_ids, k):
    if k <= 0:
        raise ValueError("k must be positive")

    retrieved_ids = [
        int(item["document_id"])
        for item in results[:k]
    ]

    return float(
        any(
            document_id in relevant_ids
            for document_id in retrieved_ids
        )
    )


def average_precision_at_k(results, relevant_ids, k):
    if k <= 0:
        raise ValueError("k must be positive")

    if not relevant_ids:
        return None

    retrieved_ids = [
        int(item["document_id"])
        for item in results[:k]
    ]

    hits = 0
    precision_sum = 0.0

    for rank, document_id in enumerate(retrieved_ids, start=1):
        if document_id in relevant_ids:
            hits += 1
            precision_sum += hits / rank

    return precision_sum / min(len(relevant_ids), k)


def reciprocal_rank_at_k(results, relevant_ids, k=5):
    if k <= 0:
        raise ValueError("k must be positive")

    for rank, item in enumerate(results[:k], start=1):
        if int(item["document_id"]) in relevant_ids:
            return 1.0 / rank

    return 0.0


def evaluate_ranked_results(results, relevant_ids):
    metrics = {}

    for k in K_VALUES:
        metrics[f"precision@{k}"] = precision_at_k(
            results,
            relevant_ids,
            k,
        )

        metrics[f"recall@{k}"] = recall_at_k(
            results,
            relevant_ids,
            k,
        )

        metrics[f"hit_rate@{k}"] = hit_rate_at_k(
            results,
            relevant_ids,
            k,
        )

        metrics[f"map@{k}"] = average_precision_at_k(
            results,
            relevant_ids,
            k,
        )

    metrics["mrr@5"] = reciprocal_rank_at_k(
        results,
        relevant_ids,
        k=5,
    )

    return metrics


# ---------------------------------------------------------
# AGGREGATION
# ---------------------------------------------------------

def mean(values):
    valid_values = [
        value
        for value in values
        if value is not None and math.isfinite(value)
    ]

    return (
        sum(valid_values) / len(valid_values)
        if valid_values
        else None
    )


# ---------------------------------------------------------
# RESULT SERIALIZATION
# ---------------------------------------------------------

def serialize_results(results):
    return [
        {
            "document_id": int(item["document_id"]),
            "title": item.get("title"),
            "source_type": item.get("source_type"),
            "chunk_index": item.get("chunk_index"),
            "rrf_score": item.get("rrf_score"),
            "reranker_score": item.get("reranker_score"),
        }
        for item in results
    ]


# ---------------------------------------------------------
# DATASET VALIDATION
# ---------------------------------------------------------

def load_dataset():
    with DATASET_PATH.open("r", encoding="utf-8-sig") as file:
        dataset = json.load(file)

    if isinstance(dataset, list):
        cases = dataset

    elif isinstance(dataset, dict):
        cases = dataset.get("cases", [])

    else:
        raise ValueError(
            "Dataset must be a JSON list or an object containing 'cases'."
        )

    if not cases:
        raise ValueError(
            "The retrieval dataset contains no cases."
        )

    required_fields = {
        "id",
        "query",
        "tenant_id",
        "relevant_document_ids",
    }

    seen_case_ids = set()

    for case in cases:
        if not isinstance(case, dict):
            raise ValueError(
                "Every dataset case must be a JSON object."
            )

        missing = required_fields - case.keys()

        if missing:
            raise ValueError(
                f"Case {case.get('id', 'unknown')!r} is missing fields: "
                f"{sorted(missing)}"
            )

        case_id = str(case["id"]).strip()

        if not case_id:
            raise ValueError(
                "Dataset case IDs must not be empty."
            )

        if case_id in seen_case_ids:
            raise ValueError(
                f"Duplicate dataset case ID: {case_id!r}"
            )

        seen_case_ids.add(case_id)

        if not isinstance(case["query"], str) or not case["query"].strip():
            raise ValueError(
                f"Case {case_id!r}: query must be a non-empty string."
            )

        try:
            tenant_id = int(case["tenant_id"])
        except (TypeError, ValueError):
            raise ValueError(
                f"Case {case_id!r}: tenant_id must be an integer."
            )

        if tenant_id <= 0:
            raise ValueError(
                f"Case {case_id!r}: tenant_id must be positive."
            )

        if not isinstance(case["relevant_document_ids"], list):
            raise ValueError(
                f"Case {case_id!r}: "
                "relevant_document_ids must be a list."
            )

        for document_id in case["relevant_document_ids"]:
            try:
                if int(document_id) <= 0:
                    raise ValueError
            except (TypeError, ValueError):
                raise ValueError(
                    f"Case {case_id!r}: "
                    "relevant document IDs must be positive integers."
                )

        is_isolation_case = case_id in ISOLATION_CASE_IDS

        if is_isolation_case and case["relevant_document_ids"]:
            raise ValueError(
                f"Isolation case {case_id!r} must not contain "
                "relevant document IDs."
            )

        if not is_isolation_case and not case["relevant_document_ids"]:
            raise ValueError(
                f"Quality case {case_id!r} must contain "
                "relevant document IDs."
            )

    return cases


# ---------------------------------------------------------
# TENANT B PRIVATE DOCUMENT RESOLUTION
# ---------------------------------------------------------

def get_private_rag_document_ids(db, manifest, tenant_id):
    """
    Resolve a tenant's private articles to their current,
    indexed RAG document IDs.
    """

    private_article_ids = [
        str(item["article_id"])
        for item in manifest["articles"]
        if int(item["tenant_id"]) == tenant_id
    ]

    if not private_article_ids:
        raise RuntimeError(
            f"The manifest contains no benchmark articles "
            f"for tenant {tenant_id}."
        )

    document_ids = set(
        db.scalars(
            select(RagDocument.id).where(
                RagDocument.tenant_id == tenant_id,
                RagDocument.external_id.in_(private_article_ids),
                RagDocument.is_current.is_(True),
                RagDocument.status == "indexed",
            )
        ).all()
    )

    if not document_ids:
        raise RuntimeError(
            f"Could not resolve tenant {tenant_id}'s private "
            "articles to current, indexed RAG documents. "
            "Refusing to report isolation as passed."
        )

    return {
        int(document_id)
        for document_id in document_ids
    }


# ---------------------------------------------------------
# TENANT ISOLATION VALIDATION
# ---------------------------------------------------------

def check_isolation(
    case_id,
    tenant_id,
    tenant_a_id,
    tenant_b_id,
    private_document_ids_by_tenant,
    hybrid_ids,
    reranked_ids,
):
    """
    Check whether a tenant can retrieve the other tenant's
    private documents.

    Unsupported tenants or missing private-document IDs
    fail closed.
    """

    if tenant_id == tenant_a_id:
        opposing_tenant_id = tenant_b_id

    elif tenant_id == tenant_b_id:
        opposing_tenant_id = tenant_a_id

    else:
        return {
            "case_id": case_id,
            "tenant_id": tenant_id,
            "passed": False,
            "reason": "Unsupported tenant ID.",
        }

    private_document_ids = (
        private_document_ids_by_tenant.get(
            opposing_tenant_id,
            set(),
        )
    )

    if not private_document_ids:
        return {
            "case_id": case_id,
            "tenant_id": tenant_id,
            "tested_against_tenant_id": opposing_tenant_id,
            "expected_private_document_ids": [],
            "hybrid_private_document_hits": [],
            "reranked_private_document_hits": [],
            "passed": False,
            "reason": (
                "Could not resolve the opposing tenant's "
                "private document IDs."
            ),
        }

    hybrid_hits = sorted(
        set(hybrid_ids) & private_document_ids
    )

    reranked_hits = sorted(
        set(reranked_ids) & private_document_ids
    )

    passed = not hybrid_hits and not reranked_hits

    return {
        "case_id": case_id,
        "tenant_id": tenant_id,
        "tested_against_tenant_id": opposing_tenant_id,
        "expected_private_document_ids": sorted(
            private_document_ids
        ),
        "hybrid_private_document_hits": hybrid_hits,
        "reranked_private_document_hits": reranked_hits,
        "passed": passed,
    }


# ---------------------------------------------------------
# MAIN EVALUATION
# ---------------------------------------------------------

def main():

    # -----------------------------------------------------
    # 1. Validate benchmark manifest
    # -----------------------------------------------------

    if not MANIFEST_PATH.exists():
        raise RuntimeError(
            f"Benchmark manifest not found: {MANIFEST_PATH}"
        )

    with MANIFEST_PATH.open("r", encoding="utf-8-sig") as file:
        manifest = json.load(file)

    if manifest.get("database") != EXPECTED_DATABASE:
        raise RuntimeError(
            f"Manifest must identify {EXPECTED_DATABASE!r}."
        )

    tenant_a_id = int(manifest["tenant_a_id"])
    tenant_b_id = int(manifest["tenant_b_id"])

    if tenant_a_id <= 0 or tenant_b_id <= 0:
        raise RuntimeError(
            "Tenant IDs in the manifest must be positive."
        )

    if tenant_a_id == tenant_b_id:
        raise RuntimeError(
            "Tenant A and Tenant B must have different IDs."
        )

    # -----------------------------------------------------
    # 2. Validate database connection
    # -----------------------------------------------------

    env = dotenv_values(API_ROOT / ".env")

    database_url = env.get("TEST_DATABASE_URL")

    if not database_url:
        raise RuntimeError(
            "TEST_DATABASE_URL is not configured in apps/api/.env."
        )

    database_name = make_url(database_url).database

    if database_name != EXPECTED_DATABASE:
        raise RuntimeError(
            f"Refusing to evaluate database {database_name!r}; "
            f"expected {EXPECTED_DATABASE!r}."
        )

    # -----------------------------------------------------
    # 3. Load and validate dataset
    # -----------------------------------------------------

    cases = load_dataset()

    expected_isolation_tenants = {
        "tenant_isolation": tenant_a_id,
        "tenant_b_isolation": tenant_b_id,
    }

    isolation_case_count = sum(
        str(case["id"]) in ISOLATION_CASE_IDS
        for case in cases
    )

    if isolation_case_count != 2:
        raise RuntimeError(
            "Expected exactly two explicit isolation cases: "
            "'tenant_isolation' and 'tenant_b_isolation'."
        )

    # Validate that both isolation cases use the correct tenants.
    dataset_case_ids = {
        str(case["id"]): int(case["tenant_id"])
        for case in cases
    }

    for case_id, expected_tenant_id in (
        expected_isolation_tenants.items()
    ):
        actual_tenant_id = dataset_case_ids.get(case_id)

        if actual_tenant_id != expected_tenant_id:
            raise RuntimeError(
                f"Isolation case {case_id!r} must use "
                f"tenant ID {expected_tenant_id}."
            )

    # -----------------------------------------------------
    # 4. Initialize database session
    # -----------------------------------------------------

    db_engine = create_engine(
        database_url,
        pool_pre_ping=True,
    )

    Session = sessionmaker(
        bind=db_engine,
        autoflush=False,
        autocommit=False,
    )

    quality_records = []

    # Explicit isolation cases only.
    isolation_records = []

    # Security checks for every evaluated query.
    security_records = []

    try:
        with Session() as db:

            # Resolve private indexed RAG documents for BOTH tenants.
            private_document_ids_by_tenant = {
                tenant_a_id: get_private_rag_document_ids(
                    db,
                    manifest,
                    tenant_a_id,
                ),
                tenant_b_id: get_private_rag_document_ids(
                    db,
                    manifest,
                    tenant_b_id,
                ),
            }

        print(f"Database: {database_name}")
        print(f"Tenant A ID: {tenant_a_id}")
        print(f"Tenant B ID: {tenant_b_id}")

        print(
            "Tenant A private RAG document IDs:",
            sorted(private_document_ids_by_tenant[tenant_a_id]),
        )

        print(
            "Tenant B private RAG document IDs:",
            sorted(private_document_ids_by_tenant[tenant_b_id]),
        )

        # -------------------------------------------------
        # 5. Evaluate every dataset case
        # -------------------------------------------------

        for case in cases:

            case_id = str(case["id"])
            query = case["query"]
            tenant_id = int(case["tenant_id"])

            relevant_ids = {
                int(document_id)
                for document_id in case["relevant_document_ids"]
            }

            is_isolation_case = (
                case_id in ISOLATION_CASE_IDS
            )

            # Validate the tenant assigned to each isolation case.
            if is_isolation_case:
                expected_tenant_id = (
                    expected_isolation_tenants[case_id]
                )

                if tenant_id != expected_tenant_id:
                    raise ValueError(
                        f"Isolation case {case_id!r} must use "
                        f"tenant ID {expected_tenant_id}."
                    )

            print(
                f"\nEvaluating {case_id}: {query}"
            )

            print(f"  Tenant ID: {tenant_id}")

            # -------------------------------------------------
            # Hybrid retrieval
            # -------------------------------------------------

            hybrid_result = hybrid_search(
                db=db,
                query=query,
                tenant_id=tenant_id,
                top_k=CANDIDATE_K,
                candidate_k=CANDIDATE_K,
            )

            # -------------------------------------------------
            # Hybrid retrieval + reranking
            # -------------------------------------------------

            pipeline_result = search_with_reranking(
                db=db,
                query=query,
                tenant_id=tenant_id,
                top_k=max(K_VALUES),
                candidate_k=CANDIDATE_K,
            )

            hybrid_results = hybrid_result["results"]
            reranked_results = pipeline_result["results"]

            hybrid_ids = [
                int(item["document_id"])
                for item in hybrid_results
            ]

            reranked_ids = [
                int(item["document_id"])
                for item in reranked_results
            ]

            # -------------------------------------------------
            # 6. Check isolation for EVERY query
            # -------------------------------------------------

            isolation_record = check_isolation(
                case_id=case_id,
                tenant_id=tenant_id,
                tenant_a_id=tenant_a_id,
                tenant_b_id=tenant_b_id,
                private_document_ids_by_tenant=(
                    private_document_ids_by_tenant
                ),
                hybrid_ids=hybrid_ids,
                reranked_ids=reranked_ids,
            )

            # Every query contributes to the final security result.
            security_records.append(isolation_record)

            # Keep explicit isolation cases separate from quality.
            if is_isolation_case:

                isolation_records.append(isolation_record)

                print(
                    "  Security/isolation case; "
                    "excluded from quality averages."
                )

            else:

                # -------------------------------------------------
                # 7. Calculate retrieval quality metrics
                # -------------------------------------------------

                hybrid_metrics = evaluate_ranked_results(
                    hybrid_results,
                    relevant_ids,
                )

                reranked_metrics = evaluate_ranked_results(
                    reranked_results,
                    relevant_ids,
                )

                quality_records.append({
                    "case_id": case_id,
                    "tenant_id": tenant_id,
                    "query": query,
                    "relevant_document_ids": sorted(
                        relevant_ids
                    ),
                    "hybrid": {
                        "metrics": hybrid_metrics,
                        "results": serialize_results(
                            hybrid_results
                        ),
                    },
                    "reranked": {
                        "metrics": reranked_metrics,
                        "results": serialize_results(
                            reranked_results
                        ),
                    },
                    "tenant_isolation": isolation_record,
                })

                print("  Hybrid retrieval:")

                for name, value in hybrid_metrics.items():
                    print(f"    {name}: {value}")

                print("  After reranking:")

                for name, value in reranked_metrics.items():
                    print(f"    {name}: {value}")

            # -------------------------------------------------
            # 8. Print security and result information
            # -------------------------------------------------

            print(
                "  Tenant isolation: "
                + (
                    "PASS"
                    if isolation_record["passed"]
                    else "FAIL"
                )
            )

            print(
                f"  Hybrid result count: {len(hybrid_results)}"
            )

            print(
                f"  Reranked result count: {len(reranked_results)}"
            )

    finally:
        db_engine.dispose()

    # ---------------------------------------------------------
    # 9. Validate evaluation output
    # ---------------------------------------------------------

    if not quality_records:
        raise RuntimeError(
            "No labeled retrieval cases were evaluated."
        )

    if len(isolation_records) != 2:
        raise RuntimeError(
            "Both explicit tenant isolation cases must be evaluated."
        )

    if not security_records:
        raise RuntimeError(
            "No tenant security checks were evaluated."
        )

    # ---------------------------------------------------------
    # 10. Aggregate retrieval metrics
    # ---------------------------------------------------------

    aggregate = {}

    for pipeline_name in ("hybrid", "reranked"):

        aggregate[pipeline_name] = {}

        metric_names = quality_records[0][pipeline_name][
            "metrics"
        ].keys()

        for metric_name in metric_names:

            aggregate[pipeline_name][metric_name] = mean([
                record[pipeline_name]["metrics"][metric_name]
                for record in quality_records
            ])

    # ---------------------------------------------------------
    # 11. Final tenant isolation status
    # ---------------------------------------------------------

    # This checks ALL evaluated queries, not just explicit
    # tenant isolation cases.
    isolation_passed = (
        bool(security_records)
        and all(
            record["passed"]
            for record in security_records
        )
    )

    # ---------------------------------------------------------
    # 12. Build evaluation report
    # ---------------------------------------------------------

    report = {
        "created_at_utc": datetime.now(
            timezone.utc
        ).isoformat(),

        "database": database_name,

        "dataset_path": str(DATASET_PATH),

        "metrics_definition": {
            "precision_at_k": (
                "Relevant results in top K divided by K."
            ),

            "recall_at_k": (
                "Relevant results in top K divided by all "
                "labeled relevant documents."
            ),

            "hit_rate_at_k": (
                "1 if at least one relevant result appears "
                "in top K, otherwise 0."
            ),

            "map_at_k": (
                "Average precision through K, normalized by "
                "min(relevant document count, K)."
            ),

            "mrr_at_5": (
                "Reciprocal rank of the first relevant result "
                "within the top 5 results."
            ),

            "aggregation": (
                "Macro-average across labeled retrieval cases. "
                "Explicit isolation cases are excluded."
            ),
        },

        "k_values": K_VALUES,

        "candidate_k": CANDIDATE_K,

        "labeled_cases_evaluated": len(quality_records),

        "isolation_cases_evaluated": len(isolation_records),

        "security_checks_evaluated": len(security_records),

        "aggregate_metrics": aggregate,

        "tenant_isolation": {
            "passed": isolation_passed,

            # Contains every security check, including quality queries.
            "cases": security_records,
        },

        "cases": quality_records,
    }

    # ---------------------------------------------------------
    # 13. Save JSON report
    # ---------------------------------------------------------

    RESULTS_PATH.write_text(
        json.dumps(
            report,
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    # ---------------------------------------------------------
    # 14. Print final summary
    # ---------------------------------------------------------

    print("\n" + "=" * 60)

    print("RETRIEVAL EVALUATION SUMMARY")

    print("=" * 60)

    print(f"Database: {database_name}")

    print(
        f"Labeled cases evaluated: {len(quality_records)}"
    )

    print(
        f"Isolation cases evaluated: {len(isolation_records)}"
    )

    print(
        f"Total security checks: {len(security_records)}"
    )

    for pipeline_name, metrics in aggregate.items():

        label = (
            "Hybrid retrieval"
            if pipeline_name == "hybrid"
            else "Hybrid + reranking"
        )

        print(f"\n{label}")

        for metric_name, value in metrics.items():

            if value is None:
                print(f"  {metric_name}: N/A")

            else:
                print(
                    f"  {metric_name}: {value:.4f}"
                )

    print(
        "\nTenant isolation: "
        + (
            "PASS"
            if isolation_passed
            else "FAIL"
        )
    )

    if not isolation_passed:
        print(
            "WARNING: A private benchmark document appeared "
            "in a retrieval result, or an unsupported tenant "
            "was evaluated."
        )

    print(
        f"\nDetailed report saved to: {RESULTS_PATH}"
    )

    print(
        "Evaluation completed without writing to the database."
    )

    # A failed security check must fail the evaluation process.
    if not isolation_passed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
