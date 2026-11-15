
import pytest

from app.services import rag_pipeline


@pytest.mark.parametrize(
    ("top_k", "candidate_k"),
    [
        (True, 5),
        (5, True),
        (1.5, 5),
        (5, 2.5),
        (0, 5),
        (5, 21),
        (6, 5),
    ],
)
def test_pipeline_rejects_invalid_limits(top_k, candidate_k):
    with pytest.raises(ValueError):
        rag_pipeline.search_with_reranking(
            db=None,
            query="test query",
            tenant_id=1,
            top_k=top_k,
            candidate_k=candidate_k,
        )


def test_pipeline_runs_retrieval_and_reranking(monkeypatch):
    retrieval_calls = {}
    reranker_calls = {}

    def fake_hybrid_search(**kwargs):
        retrieval_calls.update(kwargs)

        return {
            "query": "test query",
            "result_count": 2,
            "results": [
                {"content": "First"},
                {"content": "Second"},
            ],
        }

    def fake_rerank_results(**kwargs):
        reranker_calls.update(kwargs)
        return [{"content": "First", "reranker_score": 0.9}]

    monkeypatch.setattr(
        rag_pipeline,
        "hybrid_search",
        fake_hybrid_search,
    )
    monkeypatch.setattr(
        rag_pipeline,
        "rerank_results",
        fake_rerank_results,
    )

    result = rag_pipeline.search_with_reranking(
        db=None,
        query="test query",
        tenant_id=10,
        top_k=1,
        candidate_k=5,
    )

    assert retrieval_calls["tenant_id"] == 10
    assert retrieval_calls["top_k"] == 5
    assert reranker_calls["top_k"] == 1
    assert result["candidate_count"] == 2
    assert result["result_count"] == 1
    assert result["results"][0]["content"] == "First"


@pytest.mark.parametrize(
    "tenant_id",
    [
        True,
        False,
        0,
        -1,
        1.5,
        "10",
        None,
        2_147_483_648,
    ],
)
def test_pipeline_rejects_invalid_tenant_ids(tenant_id):
    with pytest.raises(ValueError):
        rag_pipeline.search_with_reranking(
            db=None,
            query="test query",
            tenant_id=tenant_id,
            top_k=1,
            candidate_k=5,
        )


@pytest.mark.parametrize(
    "tenant_id",
    [1, 2_147_483_647],
)
def test_pipeline_accepts_valid_tenant_ids(tenant_id, monkeypatch):
    monkeypatch.setattr(
        rag_pipeline,
        "hybrid_search",
        lambda **kwargs: {
            "query": "test query",
            "tenant_id": tenant_id,
            "result_count": 0,
            "results": [],
        },
    )

    monkeypatch.setattr(
        rag_pipeline,
        "rerank_results",
        lambda **kwargs: [],
    )

    result = rag_pipeline.search_with_reranking(
        db=None,
        query="test query",
        tenant_id=tenant_id,
        top_k=1,
        candidate_k=5,
    )

    assert result["tenant_id"] == tenant_id
    assert result["candidate_count"] == 0
    assert result["result_count"] == 0
    assert result["results"] == []
