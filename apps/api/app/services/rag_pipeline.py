
from typing import Any

from sqlalchemy.orm import Session
from app.services.rag_retrieval import _validate_tenant_id
from app.services.rag_retrieval import hybrid_search
from app.services.rag_reranker import rerank_results


def search_with_reranking(
    db: Session,
    query: str,
    tenant_id: int,
    top_k: int = 5,
    candidate_k: int = 20,
) -> dict[str, Any]:
    """
    Run hybrid retrieval followed by cross-encoder reranking.

    Returns the strongest reranked results while preserving citations
    and the original RRF scores.
    """
    if isinstance(top_k, bool) or not isinstance(top_k, int):
        raise ValueError("top_k must be an integer")

    if not 1 <= top_k <= 20:
        raise ValueError("top_k must be between 1 and 20")

    if isinstance(candidate_k, bool) or not isinstance(candidate_k, int):
        raise ValueError("candidate_k must be an integer")

    if not top_k <= candidate_k <= 20:
        raise ValueError(
            "candidate_k must be between top_k and 20"
        )

    retrieval_result = hybrid_search(
        db=db,
        query=query,
        tenant_id=tenant_id,
        top_k=candidate_k,
        candidate_k=candidate_k,
    )

    reranked_results = rerank_results(
        query=retrieval_result["query"],
        results=retrieval_result["results"],
        top_k=top_k,
    )

    return {
        **retrieval_result,
        "retrieval": "dense+full_text+rrf+cross_encoder",
        "candidate_count": retrieval_result["result_count"],
        "result_count": len(reranked_results),
        "reranker_model": "cross-encoder/ms-marco-MiniLM-L-6-v2",
        "results": reranked_results,
    }
