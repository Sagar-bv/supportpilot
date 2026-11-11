
from unittest.mock import patch

import pytest


def auth(token):
    return {"Authorization": f"Bearer {token}"}


def retrieval_result(tenant_id, results):
    """Build a minimal retrieval response for endpoint tests."""
    return {
        "query": "How do I reset my password?",
        "tenant_id": tenant_id,
        "retrieval": "dense+full_text+rrf+cross_encoder",
        "embedding_model": "test-embedding-model",
        "reranker_model": "test-reranker-model",
        "candidate_count": len(results),
        "result_count": len(results),
        "results": results,
    }


def result(
    *,
    chunk_id=101,
    document_id=201,
    version=1,
    score=2.5,
    title="Password Reset Guide",
    content="Open account settings and select Reset Password.",
):
    return {
        "chunk_id": chunk_id,
        "document_id": document_id,
        "document_version": version,
        "source_id": 301,
        "source_type": "knowledge_article",
        "title": title,
        "content": content,
        "chunk_index": 0,
        "metadata": {},
        "citation": {
            "title": title,
            "document_id": document_id,
            "version": version,
            "chunk_id": chunk_id,
        },
        "rrf_score": 0.03,
        "reranker_score": score,
    }


def test_rag_search_requires_authentication(client):
    response = client.post(
        "/api/v1/rag/search",
        json={"query": "How do I reset my password?"},
    )

    assert response.status_code == 401


def test_rag_answer_requires_authentication(client):
    response = client.post(
        "/api/v1/rag/answer",
        json={"query": "How do I reset my password?"},
    )

    assert response.status_code == 401


@pytest.mark.parametrize(
    "score",
    [-10.0, -0.01, None],
    ids=["strongly-irrelevant", "below-threshold", "missing-score"],
)
def test_irrelevant_results_do_not_call_llm(client, data, score):
    fake_result = result(score=score)

    with (
        patch(
            "app.api.v1.endpoints.rag.search_with_reranking",
            return_value=retrieval_result(
                data["tenant_b"], [fake_result]
            ),
        ) as mock_search,
        patch(
            "app.api.v1.endpoints.rag.generate_answer"
        ) as mock_generate,
    ):
        response = client.post(
            "/api/v1/rag/answer",
            headers=auth(data["token_b"]),
            json={"query": "How do I reset my password?"},
        )

    assert response.status_code == 200
    body = response.json()

    assert body["provider"] == "none"
    assert body["model"] == "none"
    assert body["citations"] == []
    assert "couldn't find relevant information" in body["answer"]

    mock_search.assert_called_once()
    assert mock_search.call_args.kwargs["tenant_id"] == data["tenant_b"]
    mock_generate.assert_not_called()


def test_answer_uses_only_relevant_results_and_citations(client, data):
    relevant = result(
        chunk_id=501,
        document_id=601,
        score=1.5,
        title="Relevant Password Guide",
        content="Use account settings to reset your password.",
    )
    irrelevant = result(
        chunk_id=502,
        document_id=602,
        score=-2.0,
        title="Unrelated Refund Guide",
        content="Refunds are processed within seven business days.",
    )

    with (
        patch(
            "app.api.v1.endpoints.rag.search_with_reranking",
            return_value=retrieval_result(
                data["tenant_b"], [relevant, irrelevant]
            ),
        ) as mock_search,
        patch(
            "app.api.v1.endpoints.rag.generate_answer",
            return_value={
                "answer": "Open account settings to reset your password.",
                "provider": "test-provider",
                "model": "test-model",
                "latency_ms": 5,
            },
        ) as mock_generate,
    ):
        response = client.post(
            "/api/v1/rag/answer",
            headers=auth(data["token_b"]),
            json={"query": "How do I reset my password?"},
        )

    assert response.status_code == 200
    body = response.json()

    assert body["tenant_id"] == data["tenant_b"]
    assert len(body["citations"]) == 1
    assert body["citations"][0] == {
        "title": "Relevant Password Guide",
        "document_id": 601,
        "version": 1,
        "chunk_id": 501,
    }

    mock_search.assert_called_once()
    assert mock_search.call_args.kwargs["tenant_id"] == data["tenant_b"]

    # The generation prompt must exclude filtered-out content.
    prompt = mock_generate.call_args.args[0]
    assert "Relevant Password Guide" in prompt
    assert "Unrelated Refund Guide" not in prompt


def test_empty_retrieval_does_not_call_llm(client, data):
    with (
        patch(
            "app.api.v1.endpoints.rag.search_with_reranking",
            return_value=retrieval_result(data["tenant_a"], []),
        ) as mock_search,
        patch(
            "app.api.v1.endpoints.rag.generate_answer"
        ) as mock_generate,
    ):
        response = client.post(
            "/api/v1/rag/answer",
            headers=auth(data["token_a"]),
            json={"query": "How do I reset my password?"},
        )

    assert response.status_code == 200
    body = response.json()

    assert body["citations"] == []
    assert body["provider"] == "none"
    assert body["model"] == "none"
    assert "couldn't find relevant information" in body["answer"]

    assert mock_search.call_args.kwargs["tenant_id"] == data["tenant_a"]
    mock_generate.assert_not_called()


def test_answer_does_not_accept_client_supplied_tenant_id(client, data):
    relevant = result(
        chunk_id=701,
        document_id=801,
        score=1.5,
        title="Tenant A Password Guide",
        content="Use account settings to reset your password.",
    )

    with (
        patch(
            "app.api.v1.endpoints.rag.search_with_reranking",
            return_value=retrieval_result(data["tenant_a"], [relevant]),
        ) as mock_search,
        patch(
            "app.api.v1.endpoints.rag.generate_answer",
            return_value={
                "answer": "Use account settings to reset your password.",
                "provider": "test-provider",
                "model": "test-model",
                "latency_ms": 5,
            },
        ),
    ):
        response = client.post(
            "/api/v1/rag/answer",
            headers=auth(data["token_a"]),
            json={
                "query": "How do I reset my password?",
                "tenant_id": data["tenant_b"],
            },
        )

    assert response.status_code == 200
    assert response.json()["tenant_id"] == data["tenant_a"]
    assert mock_search.call_args.kwargs["tenant_id"] == data["tenant_a"]


def test_generation_failure_returns_controlled_server_error(client, data):
    relevant = result(
        chunk_id=702,
        document_id=802,
        score=1.5,
        title="Password Guide",
        content="Use account settings to reset your password.",
    )

    with (
        patch(
            "app.api.v1.endpoints.rag.search_with_reranking",
            return_value=retrieval_result(data["tenant_a"], [relevant]),
        ),
        patch(
            "app.api.v1.endpoints.rag.generate_answer",
            side_effect=RuntimeError("Simulated provider failure"),
        ),
    ):
        response = client.post(
            "/api/v1/rag/answer",
            headers=auth(data["token_a"]),
            json={"query": "How do I reset my password?"},
        )

    assert response.status_code == 503
    assert response.json()["detail"] == (
        "Answer generation is temporarily unavailable."
    )
