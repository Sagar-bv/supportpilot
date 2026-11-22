import pytest

from app.agents.base import AgentStatus
from app.agents.rag_agent import ABSTENTION_ANSWER, RagAgent
from app.orchestration.execution_context import ExecutionContext
from app.tools.registry import ToolAuthorizationError


class FakeRegistry:
    def __init__(self, result=None, error=None):
        self.result = result
        self.error = error
        self.call = None

    def execute(self, **kwargs):
        self.call = kwargs

        if self.error:
            raise self.error

        return self.result


@pytest.fixture
def context():
    return ExecutionContext.create(
        user_id=10,
        tenant_id=20,
        user_role="agent",
    )


def test_rag_agent_generates_grounded_answer(
    context,
    monkeypatch,
):
    registry = FakeRegistry(
        result={
            "retrieval": "dense+full_text+rrf+cross_encoder",
            "results": [
                {
                    "title": "Password Reset",
                    "content": "Use the password reset link.",
                    "citation": {
                        "document_id": 5,
                        "version": 1,
                        "chunk_id": 12,
                    },
                    "reranker_score": 0.8,
                }
            ],
        }
    )

    captured = {}

    def fake_generate_answer(prompt):
        captured["prompt"] = prompt
        return {
            "answer": "Use the password reset link.",
            "provider": "groq",
            "model": "test-model",
            "latency_ms": 120,
        }

    monkeypatch.setattr(
        "app.agents.rag_agent.generate_answer",
        fake_generate_answer,
    )

    agent = RagAgent(registry)

    result = agent.run(
        context,
        {"query": "How do I reset my password?"},
    )

    assert result.status == AgentStatus.SUCCESS
    assert result.output["answer"] == "Use the password reset link."
    assert result.output["provider"] == "groq"
    assert result.output["result_count"] == 1
    assert result.citations[0]["chunk_id"] == 12
    assert "Use the password reset link." in captured["prompt"]
    assert '"citation"' not in captured["prompt"]
    assert '"document_id"' not in captured["prompt"]
    assert '"chunk_id"' not in captured["prompt"]
    assert registry.call["context"].tenant_id == 20
    assert registry.call["agent_name"] == "rag_agent"


def test_rag_agent_abstains_without_relevant_evidence(
    context,
    monkeypatch,
):
    registry = FakeRegistry(
        result={
            "retrieval": "dense+full_text+rrf+cross_encoder",
            "results": [
                {
                    "title": "Irrelevant article",
                    "content": "Unrelated content.",
                    "citation": {"chunk_id": 10},
                    "reranker_score": -0.2,
                }
            ],
        }
    )

    def generation_must_not_run(prompt):
        pytest.fail("Generation must not run without relevant evidence")

    monkeypatch.setattr(
        "app.agents.rag_agent.generate_answer",
        generation_must_not_run,
    )

    result = RagAgent(registry).run(
        context,
        {"query": "How do I reset my password?"},
    )

    assert result.status == AgentStatus.SUCCESS
    assert result.output["answer"] == ABSTENTION_ANSWER
    assert result.citations == []
    assert result.metadata["abstained"] is True


def test_rag_agent_deduplicates_citations(
    context,
    monkeypatch,
):
    registry = FakeRegistry(
        result={
            "results": [
                {
                    "title": "Article",
                    "content": "First chunk.",
                    "citation": {"chunk_id": 10},
                    "reranker_score": 0.8,
                },
                {
                    "title": "Article",
                    "content": "Duplicate chunk.",
                    "citation": {"chunk_id": 10},
                    "reranker_score": 0.7,
                },
            ]
        }
    )

    monkeypatch.setattr(
        "app.agents.rag_agent.generate_answer",
        lambda prompt: {
            "answer": "Grounded answer.",
            "provider": "groq",
            "model": "test-model",
            "latency_ms": 50,
        },
    )

    result = RagAgent(registry).run(
        context,
        {"query": "Explain this article"},
    )

    assert result.status == AgentStatus.SUCCESS
    assert result.output["result_count"] == 1
    assert len(result.citations) == 1


@pytest.mark.parametrize(
    "task",
    [
        {},
        {"query": ""},
        {"query": "ab"},
        {"query": "valid question", "top_k": 0},
        {"query": "valid question", "top_k": True},
        {"query": "valid question", "tenant_id": 999},
    ],
)
def test_rag_agent_rejects_invalid_tasks(context, task):
    registry = FakeRegistry()
    result = RagAgent(registry).run(context, task)

    assert result.status == AgentStatus.FAILURE
    assert registry.call is None


def test_rag_agent_handles_tool_authorization_failure(context):
    registry = FakeRegistry(
        error=ToolAuthorizationError("Not authorized")
    )

    result = RagAgent(registry).run(
        context,
        {"query": "How do I reset my password?"},
    )

    assert result.status == AgentStatus.FAILURE
    assert result.error_code == "tool_not_authorized"


def test_rag_agent_handles_generation_failure(
    context,
    monkeypatch,
):
    registry = FakeRegistry(
        result={
            "results": [
                {
                    "title": "Password Reset",
                    "content": "Use the reset link.",
                    "citation": {"chunk_id": 12},
                    "reranker_score": 0.8,
                }
            ]
        }
    )

    def fail_generation(prompt):
        raise RuntimeError("Provider unavailable")

    monkeypatch.setattr(
        "app.agents.rag_agent.generate_answer",
        fail_generation,
    )

    result = RagAgent(registry).run(
        context,
        {"query": "How do I reset my password?"},
    )

    assert result.status == AgentStatus.FAILURE
    assert result.error_code == "answer_generation_failed"
