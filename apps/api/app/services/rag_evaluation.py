from math import log2
from typing import Any

from sqlalchemy.orm import Session

from app.services.rag_retrieval import hybrid_search
from app.services.rag_reranker import rerank_results

# Initial smoke-test dataset based on the two indexed articles.
# Expand this with verified labels as the knowledge base grows.
EVALUATION_CASES = [
    {
        "query": "How do I reset a password?",
        "relevant_document_ids": [1],
    },
    {
        "query": "How can I troubleshoot login errors?",
        "relevant_document_ids": [2],
    },
]


def recall_at_k(
    ranked_ids: list[int],
    relevant_ids: set[int],
    k: int,
) -> float:
    if not relevant_ids:
        return 0.0

    retrieved = set(ranked_ids[:k])
    return len(retrieved & relevant_ids) / len(relevant_ids)


def reciprocal_rank(
    ranked_ids: list[int],
    relevant_ids: set[int],
) -> float:
    for rank, document_id in enumerate(ranked_ids, start=1):
        if document_id in relevant_ids:
            return 1.0 / rank

    return 0.0


def ndcg_at_k(
    ranked_ids: list[int],
    relevant_ids: set[int],
    k: int,
) -> float:
    if not relevant_ids:
        return 0.0

    dcg = sum(
        1.0 / log2(rank + 1)
        for rank, document_id in enumerate(ranked_ids[:k], start=1)
        if document_id in relevant_ids
    )

    ideal_hits = min(len(relevant_ids), k)
    ideal_dcg = sum(1.0 / log2(rank + 1) for rank in range(1, ideal_hits + 1))

    return dcg / ideal_dcg if ideal_dcg else 0.0


def _metrics(
    ranked_ids: list[int],
    relevant_ids: set[int],
    k: int,
) -> dict[str, float]:
    return {
        f"recall@{k}": recall_at_k(ranked_ids, relevant_ids, k),
        "mrr": reciprocal_rank(ranked_ids, relevant_ids),
        f"ndcg@{k}": ndcg_at_k(ranked_ids, relevant_ids, k),
    }


def evaluate_retrieval(
    db: Session,
    tenant_id: int,
    cases: list[dict[str, Any]] | None = None,
    k: int = 5,
    candidate_k: int = 20,
) -> dict[str, Any]:
    """Compare hybrid retrieval and hybrid retrieval plus reranking."""

    if not 1 <= k <= 20:
        raise ValueError("k must be between 1 and 20")

    if not k <= candidate_k <= 20:
        raise ValueError("candidate_k must be between k and 20")

    test_cases = cases if cases is not None else EVALUATION_CASES

    if not test_cases:
        raise ValueError("At least one evaluation case is required")

    hybrid_totals = {
        f"recall@{k}": 0.0,
        "mrr": 0.0,
        f"ndcg@{k}": 0.0,
    }
    reranked_totals = dict(hybrid_totals)
    details = []

    for case in test_cases:
        query = case["query"]
        relevant_ids = {
            int(document_id) for document_id in case["relevant_document_ids"]
        }

        if not query.strip() or not relevant_ids:
            raise ValueError(
                "Each case needs a non-empty query and relevant document IDs"
            )

        hybrid_result = hybrid_search(
            db=db,
            query=query,
            tenant_id=tenant_id,
            top_k=candidate_k,
            candidate_k=candidate_k,
        )

        hybrid_results = hybrid_result["results"]

        reranked_results = rerank_results(
            query=query,
            results=hybrid_results,
            top_k=candidate_k,
        )

        hybrid_ids = [item["document_id"] for item in hybrid_results]
        reranked_ids = [item["document_id"] for item in reranked_results]

        hybrid_metrics = _metrics(hybrid_ids, relevant_ids, k)
        reranked_metrics = _metrics(reranked_ids, relevant_ids, k)

        for metric, value in hybrid_metrics.items():
            hybrid_totals[metric] += value

        for metric, value in reranked_metrics.items():
            reranked_totals[metric] += value

        details.append(
            {
                "query": query,
                "relevant_document_ids": sorted(relevant_ids),
                "hybrid_document_ids": hybrid_ids,
                "reranked_document_ids": reranked_ids,
                "hybrid_metrics": hybrid_metrics,
                "reranked_metrics": reranked_metrics,
            }
        )

    count = len(test_cases)

    return {
        "tenant_id": tenant_id,
        "evaluation_cases": count,
        "k": k,
        "candidate_k": candidate_k,
        "hybrid_average": {
            metric: round(value / count, 4) for metric, value in hybrid_totals.items()
        },
        "reranked_average": {
            metric: round(value / count, 4) for metric, value in reranked_totals.items()
        },
        "details": details,
        "warning": (
            "Smoke-test metrics only. Validate labels and expand the "
            "dataset before drawing conclusions about retrieval quality."
        ),
    }
