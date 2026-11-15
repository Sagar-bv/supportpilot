
import pytest

from app.services import rag_reranker


class FakeReranker:
    def __init__(self, scores):
        self.scores = scores
        self.received_pairs = None

    def predict(self, pairs, **kwargs):
        self.received_pairs = pairs
        return self.scores


def test_reranker_sorts_results_by_score(monkeypatch):
    model = FakeReranker([0.2, 0.9, 0.5])
    monkeypatch.setattr(rag_reranker, "get_reranker", lambda: model)

    results = [
        {"title": "A", "content": "First"},
        {"title": "B", "content": "Second"},
        {"title": "C", "content": "Third"},
    ]

    ranked = rag_reranker.rerank_results(
        "test query",
        results,
        top_k=2,
    )

    assert [item["title"] for item in ranked] == ["B", "C"]
    assert ranked[0]["reranker_score"] == 0.9
    assert len(ranked) == 2
    assert "reranker_score" not in results[0]


@pytest.mark.parametrize("score", [float("nan"), float("inf"), float("-inf")])
def test_reranker_rejects_non_finite_scores(monkeypatch, score):
    model = FakeReranker([score])
    monkeypatch.setattr(rag_reranker, "get_reranker", lambda: model)

    with pytest.raises(ValueError, match="non-finite"):
        rag_reranker.rerank_results(
            "test query",
            [{"content": "Some content"}],
        )


def test_reranker_rejects_score_count_mismatch(monkeypatch):
    model = FakeReranker([0.8])
    monkeypatch.setattr(rag_reranker, "get_reranker", lambda: model)

    results = [
        {"content": "First"},
        {"content": "Second"},
    ]

    with pytest.raises(ValueError, match="score count"):
        rag_reranker.rerank_results("test query", results)


def test_reranker_rejects_boolean_top_k():
    with pytest.raises(ValueError, match="integer"):
        rag_reranker.rerank_results(
            "test query",
            [{"content": "Some content"}],
            top_k=True,
        )


def test_reranker_rejects_missing_content():
    with pytest.raises(ValueError, match="string content"):
        rag_reranker.rerank_results(
            "test query",
            [{"title": "Missing content"}],
        )


def test_reranker_returns_empty_for_no_results():
    assert rag_reranker.rerank_results("test query", []) == []
