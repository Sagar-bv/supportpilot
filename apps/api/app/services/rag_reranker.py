from functools import lru_cache
from typing import Any

from sentence_transformers import CrossEncoder

RERANKER_MODEL = "cross-encoder/ms-marco-MiniLM-L-6-v2"
MAX_CANDIDATES = 50


@lru_cache(maxsize=1)
def get_reranker() -> CrossEncoder:
    """Load and cache the cross-encoder model once per process."""
    return CrossEncoder(RERANKER_MODEL)


def rerank_results(
    query: str,
    results: list[dict[str, Any]],
    top_k: int = 5,
) -> list[dict[str, Any]]:
    """
    Rerank hybrid-retrieval results by query-passage relevance.

    The input result dictionaries and their citation metadata are preserved.
    A new reranker_score field is added to each returned result.
    """
    query = query.strip()

    if not query:
        raise ValueError("query cannot be empty")

    if not 1 <= top_k <= 20:
        raise ValueError("top_k must be between 1 and 20")

    if len(results) > MAX_CANDIDATES:
        raise ValueError(f"At most {MAX_CANDIDATES} candidates can be reranked")

    if not results:
        return []

    model = get_reranker()

    pairs = [(query, str(result["content"])) for result in results]

    scores = model.predict(
        pairs,
        show_progress_bar=False,
        convert_to_numpy=True,
    )

    reranked = []

    for result, score in zip(results, scores):
        item = dict(result)
        item["reranker_score"] = float(score)
        reranked.append(item)

    reranked.sort(
        key=lambda item: item["reranker_score"],
        reverse=True,
    )

    return reranked[:top_k]
