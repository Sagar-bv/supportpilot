
import pytest

from app.agents.base import AgentResult, AgentStatus, BaseAgent
from app.agents.registry import AgentRegistry
from app.orchestration.execution_context import ExecutionContext
from app.orchestration.orchestrator import WorkflowOrchestrator
from app.orchestration.workflow_state import WorkflowStatus
from app.orchestration.workflow_state import (
    WorkflowState,
    WorkflowStatus,
)


class FakeAgent(BaseAgent):
    def __init__(self, name, result=None):
        self.name = name
        self.result = result
        self.received_context = None
        self.received_task = None

    def run(self, context, task):
        self.received_context = context
        self.received_task = task
        return self.result


@pytest.fixture
def context():
    return ExecutionContext.create(
        user_id=1,
        tenant_id=1,
        user_role="agent",
    )


def make_registry(supervisor_result, rag_result=None):
    registry = AgentRegistry()

    supervisor = FakeAgent(
        "supervisor_agent",
        supervisor_result,
    )

    rag = FakeAgent(
        "rag_agent",
        rag_result or AgentResult.success(
            agent_name="rag_agent",
            output={"answer": "Your password can be reset from settings."},
            citations=[],
        ),
    )

    registry.register(supervisor)
    registry.register(rag)

    return registry, supervisor, rag


def test_orchestrator_executes_rag_after_supervisor_routes(
    context,
):
    supervisor_result = AgentResult.success(
        agent_name="supervisor_agent",
        output={
            "decision": "ready_for_delegation",
            "intended_agent": "rag_agent",
        },
    )

    registry, supervisor, rag = make_registry(
        supervisor_result
    )

    orchestrator = WorkflowOrchestrator(registry)

    workflow = orchestrator.run(
        context,
        "How do I reset my password?",
    )

    assert workflow.status == WorkflowStatus.COMPLETED
    assert workflow.current_agent == "rag_agent"
    assert workflow.completed_agents == [
        "supervisor_agent",
        "rag_agent",
    ]

    assert supervisor.received_task == {
        "message": "How do I reset my password?",
    }

    assert rag.received_task == {
        "query": "How do I reset my password?",
    }

    assert len(workflow.agent_results) == 2


def test_orchestrator_preserves_rag_answer(context):
    supervisor_result = AgentResult.success(
        agent_name="supervisor_agent",
        output={
            "decision": "ready_for_delegation",
            "intended_agent": "rag_agent",
        },
    )

    rag_result = AgentResult.success(
        agent_name="rag_agent",
        output={"answer": "Reset your password in account settings."},
    )

    registry, _, _ = make_registry(
        supervisor_result,
        rag_result,
    )

    workflow = WorkflowOrchestrator(registry).run(
        context,
        "How do I reset my password?",
    )

    assert workflow.status == WorkflowStatus.COMPLETED
    assert workflow.agent_results[-1].output["answer"] == (
        "Reset your password in account settings."
    )


def test_orchestrator_stops_when_supervisor_needs_review(context):
    supervisor_result = AgentResult(
        agent_name="supervisor_agent",
        status=AgentStatus.NEEDS_REVIEW,
        output={
            "decision": "needs_review",
            "review_reason": "low_classification_confidence",
        },
    )

    registry, _, rag = make_registry(supervisor_result)

    workflow = WorkflowOrchestrator(registry).run(
        context,
        "I need some help.",
    )

    assert workflow.status == WorkflowStatus.AWAITING_REVIEW
    assert workflow.current_agent == "supervisor_agent"
    assert len(workflow.agent_results) == 1
    assert rag.received_task is None


def test_orchestrator_stops_when_supervisor_fails(context):
    supervisor_result = AgentResult.failure(
        agent_name="supervisor_agent",
        error_code="classification_failed",
    )

    registry, _, rag = make_registry(supervisor_result)

    workflow = WorkflowOrchestrator(registry).run(
        context,
        "How do I reset my password?",
    )

    assert workflow.status == WorkflowStatus.FAILED
    assert workflow.failure_code == "classification_failed"
    assert rag.received_task is None


def test_orchestrator_rejects_unsupported_route(context):
    supervisor_result = AgentResult.success(
        agent_name="supervisor_agent",
        output={
            "decision": "ready_for_delegation",
            "intended_agent": "customer_agent",
        },
    )

    registry, _, rag = make_registry(supervisor_result)

    workflow = WorkflowOrchestrator(registry).run(
        context,
        "Show me my account information.",
    )

    assert workflow.status == WorkflowStatus.AWAITING_REVIEW
    assert workflow.current_agent == "supervisor_agent"
    assert rag.received_task is None


def test_orchestrator_handles_specialist_failure(context):
    supervisor_result = AgentResult.success(
        agent_name="supervisor_agent",
        output={
            "decision": "ready_for_delegation",
            "intended_agent": "rag_agent",
        },
    )

    rag_result = AgentResult.failure(
        agent_name="rag_agent",
        error_code="knowledge_retrieval_failed",
        retryable=True,
    )

    registry, _, _ = make_registry(
        supervisor_result,
        rag_result,
    )

    workflow = WorkflowOrchestrator(registry).run(
        context,
        "How do I reset my password?",
    )

    assert workflow.status == WorkflowStatus.FAILED
    assert workflow.failure_code == "knowledge_retrieval_failed"
    assert workflow.completed_agents == ["supervisor_agent"]


def test_orchestrator_rejects_invalid_supervisor_identity(context):
    supervisor_result = AgentResult.success(
        agent_name="classification_agent",
        output={
            "decision": "ready_for_delegation",
            "intended_agent": "rag_agent",
        },
    )

    registry, _, rag = make_registry(supervisor_result)

    workflow = WorkflowOrchestrator(registry).run(
        context,
        "How do I reset my password?",
    )

    assert workflow.status == WorkflowStatus.FAILED
    assert workflow.failure_code == "invalid_supervisor_identity"
    assert rag.received_task is None


def test_orchestrator_handles_confirmed_handoff(context):
    registry = AgentRegistry()
    orchestrator = WorkflowOrchestrator(registry)

    workflow = WorkflowState(workflow_id="handoff-test")
    workflow.transition(WorkflowStatus.RUNNING)

    result = AgentResult(
        agent_name="escalation_agent",
        status=AgentStatus.HANDOFF,
        output={
            "handoff_confirmed": True,
            "handoff_id": "handoff-123",
        },
    )

    orchestrator._handle_result(workflow, result)

    assert workflow.status == WorkflowStatus.HANDED_OFF


def test_orchestrator_does_not_claim_unconfirmed_handoff(context):
    registry = AgentRegistry()
    orchestrator = WorkflowOrchestrator(registry)

    workflow = WorkflowState(workflow_id="unconfirmed-handoff")
    workflow.transition(WorkflowStatus.RUNNING)

    result = AgentResult(
        agent_name="escalation_agent",
        status=AgentStatus.HANDOFF,
        output={
            "handoff_confirmed": False,
        },
    )

    orchestrator._handle_result(workflow, result)

    assert workflow.status == WorkflowStatus.AWAITING_REVIEW


def test_orchestrator_fails_on_unexpected_agent_status(context):
    registry = AgentRegistry()
    orchestrator = WorkflowOrchestrator(registry)

    workflow = WorkflowState(workflow_id="unexpected-status")
    workflow.transition(WorkflowStatus.RUNNING)

    result = AgentResult(
        agent_name="rag_agent",
        status="unexpected",
    )

    orchestrator._handle_result(workflow, result)

    assert workflow.status == WorkflowStatus.FAILED
    assert workflow.failure_code == "unsupported_agent_outcome"
