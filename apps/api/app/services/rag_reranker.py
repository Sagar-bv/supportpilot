
import math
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

    The input result dictionaries and citation metadata are preserved.
    A finite reranker_score is added to each returned result.
    """
    if not isinstance(query, str) or not query.strip():
        raise ValueError("query cannot be empty")

    if isinstance(top_k, bool) or not isinstance(top_k, int):
        raise ValueError("top_k must be an integer")

    if not 1 <= top_k <= 20:
        raise ValueError("top_k must be between 1 and 20")

    if not isinstance(results, list):
        raise ValueError("results must be a list")

    if len(results) > MAX_CANDIDATES:
        raise ValueError(
            f"At most {MAX_CANDIDATES} candidates can be reranked"
        )

    if not results:
        return []

    for result in results:
        if not isinstance(result, dict):
            raise ValueError("Each result must be a dictionary")

        if not isinstance(result.get("content"), str):
            raise ValueError("Each result must contain string content")

    model = get_reranker()

    pairs = [(query.strip(), result["content"]) for result in results]

    raw_scores = model.predict(
        pairs,
        show_progress_bar=False,
        convert_to_numpy=True,
    )

    try:
        scores = list(raw_scores)
    except TypeError as exc:
        raise ValueError("Reranker returned invalid scores") from exc

    if len(scores) != len(results):
        raise ValueError(
            "Reranker score count does not match candidate count"
        )

    reranked = []

    for result, raw_score in zip(results, scores):
        try:
            score = float(raw_score)
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError("Reranker returned a non-numeric score") from exc

        if not math.isfinite(score):
            raise ValueError("Reranker returned a non-finite score")

        item = dict(result)
        item["reranker_score"] = score
        reranked.append(item)

    reranked.sort(
        key=lambda item: item["reranker_score"],
        reverse=True,
    )

    return reranked[:top_k]
