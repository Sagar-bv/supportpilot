import pytest

from app.agents.base import AgentResult, AgentStatus, BaseAgent
from app.agents.registry import AgentRegistry
from app.agents.supervisor_agent import (
    AGENT_NAME,
    CLASSIFICATION_AGENT_NAME,
    SupervisorAgent,
)
from app.orchestration.execution_context import ExecutionContext


VALID_CLASSIFICATION = {
    "intent": "knowledge_question",
    "category": "account_access",
    "priority": "high",
    "confidence": 0.94,
    "recommended_agent": "rag_agent",
    "requires_human": False,
    "reasoning_summary": "The customer needs account access assistance.",
}


class FakeAgent(BaseAgent):
    def __init__(self, name, result=None):
        self.name = name
        self.result = result

    def run(self, context, task):
        return self.result


def make_classification_result(data=None):
    return AgentResult.success(
        agent_name=CLASSIFICATION_AGENT_NAME,
        output={
            "classification": (
                VALID_CLASSIFICATION.copy()
                if data is None
                else data
            )
        },
        metadata={
            "provider": "groq",
            "model": "test-model",
            "latency_ms": 100,
        },
    )


@pytest.fixture
def context():
    return ExecutionContext.create(
        user_id=1,
        tenant_id=1,
        user_role="agent",
    )


def make_supervisor(classification_result, available_agents=()):
    registry = AgentRegistry()

    registry.register(
        FakeAgent(
            CLASSIFICATION_AGENT_NAME,
            classification_result,
        )
    )

    for name in available_agents:
        registry.register(FakeAgent(name))

    return SupervisorAgent(registry)


def test_supervisor_routes_knowledge_question(context):
    supervisor = make_supervisor(
        make_classification_result(),
        ["rag_agent"],
    )

    result = supervisor.run(
        context,
        {"message": "How do I reset my account password?"},
    )

    assert result.agent_name == AGENT_NAME
    assert result.status == AgentStatus.SUCCESS
    assert result.output["decision"] == "ready_for_delegation"
    assert result.output["intended_agent"] == "rag_agent"
    assert result.metadata["classification_provider"] == "groq"


def test_supervisor_does_not_trust_recommended_agent(context):
    data = {
        **VALID_CLASSIFICATION,
        "intent": "knowledge_question",
        "recommended_agent": "customer_agent",
    }

    supervisor = make_supervisor(
        make_classification_result(data),
        ["rag_agent", "customer_agent"],
    )

    result = supervisor.run(
        context,
        {"message": "How do I reset my password?"},
    )

    assert result.status == AgentStatus.SUCCESS
    assert result.output["intended_agent"] == "rag_agent"


def test_supervisor_requires_review_for_unavailable_specialist(context):
    data = {
        **VALID_CLASSIFICATION,
        "intent": "customer_information",
        "recommended_agent": "customer_agent",
    }

    supervisor = make_supervisor(
        make_classification_result(data),
    )

    result = supervisor.run(
        context,
        {"message": "Show me my customer account details."},
    )

    assert result.status == AgentStatus.NEEDS_REVIEW
    assert result.output["decision"] == "needs_review"
    assert result.output["review_reason"] == "specialist_unavailable"
    assert result.output["intended_agent"] == "customer_agent"


def test_supervisor_human_requirement_overrides_normal_route(context):
    data = {
        **VALID_CLASSIFICATION,
        "intent": "knowledge_question",
        "requires_human": True,
    }

    supervisor = make_supervisor(
        make_classification_result(data),
        ["escalation_agent"],
    )

    result = supervisor.run(
        context,
        {"message": "I need help with my account."},
    )

    assert result.status == AgentStatus.SUCCESS
    assert result.output["intended_agent"] == "escalation_agent"


def test_supervisor_requires_review_for_low_confidence(context):
    data = {
        **VALID_CLASSIFICATION,
        "confidence": 0.50,
    }

    supervisor = make_supervisor(
        make_classification_result(data),
        ["rag_agent"],
    )

    result = supervisor.run(
        context,
        {"message": "I need some help."},
    )

    assert result.status == AgentStatus.NEEDS_REVIEW
    assert result.output["review_reason"] == (
        "low_classification_confidence"
    )


def test_supervisor_requires_review_for_unclear_intent(context):
    data = {
        **VALID_CLASSIFICATION,
        "intent": "unclear",
        "recommended_agent": None,
    }

    supervisor = make_supervisor(
        make_classification_result(data),
    )

    result = supervisor.run(
        context,
        {"message": "I need some help."},
    )

    assert result.status == AgentStatus.NEEDS_REVIEW
    assert result.output["review_reason"] == "unclear_customer_intent"


def test_supervisor_handles_classification_failure(context):
    failed_result = AgentResult.failure(
        CLASSIFICATION_AGENT_NAME,
        error_code="classification_generation_failed",
        retryable=True,
    )

    supervisor = make_supervisor(failed_result)

    result = supervisor.run(
        context,
        {"message": "I need help with my account."},
    )

    assert result.status == AgentStatus.FAILURE
    assert result.error_code == "classification_failed"
    assert result.retryable is True


def test_supervisor_rejects_invalid_classification(context):
    supervisor = make_supervisor(
        make_classification_result({
            "intent": "unsupported_intent",
        })
    )

    result = supervisor.run(
        context,
        {"message": "I need help with my account."},
    )

    assert result.status == AgentStatus.FAILURE
    assert result.error_code == "invalid_classification_result"


def test_supervisor_rejects_invalid_task(context):
    supervisor = make_supervisor(make_classification_result())

    result = supervisor.run(context, None)

    assert result.status == AgentStatus.FAILURE
    assert result.error_code == "invalid_task"


def test_supervisor_rejects_unsupported_task_fields(context):
    supervisor = make_supervisor(make_classification_result())

    result = supervisor.run(
        context,
        {
            "message": "I need help.",
            "tenant_id": 999,
        },
    )

    assert result.status == AgentStatus.FAILURE
    assert result.error_code == "unsupported_task_field"


def test_supervisor_rejects_missing_classification_agent(context):
    registry = AgentRegistry()
    supervisor = SupervisorAgent(registry)

    result = supervisor.run(
        context,
        {"message": "I need help with my account."},
    )

    assert result.status == AgentStatus.FAILURE
    assert result.error_code == "classification_agent_unavailable"


@pytest.mark.parametrize(
    "message",
    [None, 123, "", "ab", "x" * 2001],
)
def test_supervisor_rejects_invalid_message(context, message):
    supervisor = make_supervisor(make_classification_result())

    result = supervisor.run(
        context,
        {"message": message},
    )

    assert result.status == AgentStatus.FAILURE
    assert result.error_code == "invalid_message"
