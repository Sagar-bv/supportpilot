ï»¿from unittest.mock import Mock

import pytest

from app.agents.base import AgentStatus
from app.agents.classification_agent import (
    AGENT_NAME,
    ClassificationAgent,
)
from app.orchestration.execution_context import ExecutionContext
from app.schemas.classification import ClassificationOutput
from app.services.classification_generation import ClassificationOutputError
from app.services import classification_generation


@pytest.fixture
def context():
    return ExecutionContext.create(
        user_id=1,
        tenant_id=1,
        user_role="agent",
    )


@pytest.fixture
def agent():
    return ClassificationAgent()


@pytest.fixture
def classification():
    return ClassificationOutput(
        intent="knowledge_question",
        category="account_access",
        priority="high",
        confidence=0.94,
        recommended_agent="rag_agent",
        requires_human=False,
        reasoning_summary="The customer needs help accessing an account.",
    )


def test_classification_agent_returns_success(
    monkeypatch,
    context,
    agent,
    classification,
):
    monkeypatch.setattr(
        "app.agents.classification_agent.generate_classification",
        lambda message: {
            "classification": classification,
            "provider": "groq",
            "model": "test-model",
            "latency_ms": 120,
        },
    )

    result = agent.run(
        context,
        {"message": "I cannot log in to my account."},
    )

    assert result.agent_name == AGENT_NAME
    assert result.status == AgentStatus.SUCCESS
    assert result.output["classification"] == classification.model_dump()
    assert result.metadata["provider"] == "groq"
    assert result.metadata["model"] == "test-model"
    assert result.metadata["latency_ms"] == 120
    assert result.citations == []


@pytest.mark.parametrize(
    "task",
    [
        None,
        "not a dictionary",
        [],
    ],
)
def test_classification_agent_rejects_invalid_task(
    context,
    agent,
    task,
):
    result = agent.run(context, task)

    assert result.status == AgentStatus.FAILURE
    assert result.error_code == "invalid_task"


def test_classification_agent_rejects_unsupported_task_fields(
    context,
    agent,
):
    result = agent.run(
        context,
        {
            "message": "I cannot log in.",
            "tenant_id": 999,
        },
    )

    assert result.status == AgentStatus.FAILURE
    assert result.error_code == "unsupported_task_field"


@pytest.mark.parametrize(
    "message",
    [
        None,
        123,
        "",
        "  ",
        "ab",
        "x" * 2001,
    ],
)
def test_classification_agent_rejects_invalid_message(
    context,
    agent,
    message,
):
    result = agent.run(context, {"message": message})

    assert result.status == AgentStatus.FAILURE
    assert result.error_code == "invalid_message"


def test_classification_agent_handles_invalid_model_output(
    monkeypatch,
    context,
    agent,
):
    def fail_generation(message):
        raise ClassificationOutputError("Invalid model output")

    monkeypatch.setattr(
        "app.agents.classification_agent.generate_classification",
        fail_generation,
    )

    result = agent.run(
        context,
        {"message": "I need help with my account."},
    )

    assert result.status == AgentStatus.FAILURE
    assert result.error_code == "invalid_classification_output"


def test_classification_agent_handles_provider_failure(
    monkeypatch,
    context,
    agent,
):
    def fail_generation(message):
        raise RuntimeError("Provider unavailable")

    monkeypatch.setattr(
        "app.agents.classification_agent.generate_classification",
        fail_generation,
    )

    result = agent.run(
        context,
        {"message": "I need help with my account."},
    )

    assert result.status == AgentStatus.FAILURE
    assert result.error_code == "classification_generation_failed"


def test_classification_agent_does_not_accept_tool_arguments(
    context,
    agent,
):
    result = agent.run(
        context,
        {
            "message": "Update my ticket.",
            "ticket_id": 123,
            "status": "resolved",
        },
    )

    assert result.status == AgentStatus.FAILURE
    assert result.error_code == "unsupported_task_field"
