import pytest

from app.agents.base import AgentResult, AgentStatus
from app.orchestration.workflow_state import (
    WorkflowState,
    WorkflowStatus,
)


@pytest.fixture
def workflow():
    return WorkflowState(workflow_id="test-workflow-001")


def test_workflow_starts_as_received(workflow):
    assert workflow.status == WorkflowStatus.RECEIVED
    assert workflow.current_agent is None
    assert workflow.completed_agents == []
    assert workflow.agent_results == []


def test_workflow_can_start(workflow):
    workflow.transition(WorkflowStatus.RUNNING)

    assert workflow.status == WorkflowStatus.RUNNING


def test_workflow_records_successful_agent(workflow):
    workflow.transition(WorkflowStatus.RUNNING)

    result = AgentResult.success(
        agent_name="rag_agent",
        output={"answer": "Test answer"},
    )

    workflow.record_result(result)

    assert workflow.current_agent == "rag_agent"
    assert "rag_agent" in workflow.completed_agents
    assert workflow.agent_results == [result]


def test_workflow_records_failed_agent(workflow):
    workflow.transition(WorkflowStatus.RUNNING)

    result = AgentResult.failure(
        agent_name="rag_agent",
        error_code="retrieval_failed",
    )

    workflow.record_result(result)

    assert workflow.failure_code == "retrieval_failed"
    assert workflow.current_agent == "rag_agent"
    assert "rag_agent" not in workflow.completed_agents


@pytest.mark.parametrize(
    "status",
    [
        AgentStatus.NEEDS_REVIEW,
        AgentStatus.HANDOFF,
    ],
)
def test_non_success_agent_results_are_not_marked_completed(
    workflow,
    status,
):
    workflow.transition(WorkflowStatus.RUNNING)

    result = AgentResult(
        agent_name="quality_agent",
        status=status,
    )

    workflow.record_result(result)

    assert workflow.current_agent == "quality_agent"
    assert "quality_agent" not in workflow.completed_agents
    assert workflow.failure_code is None


def test_workflow_rejects_invalid_transition(workflow):
    with pytest.raises(ValueError):
        workflow.transition(WorkflowStatus.COMPLETED)


def test_workflow_cannot_record_result_before_running(workflow):
    result = AgentResult.success(
        agent_name="rag_agent",
        output={"answer": "Test"},
    )

    with pytest.raises(RuntimeError):
        workflow.record_result(result)


def test_completed_workflow_is_terminal(workflow):
    workflow.transition(WorkflowStatus.RUNNING)
    workflow.transition(WorkflowStatus.COMPLETED)

    with pytest.raises(ValueError):
        workflow.transition(WorkflowStatus.RUNNING)


def test_workflow_can_transition_to_handoff(workflow):
    workflow.transition(WorkflowStatus.RUNNING)
    workflow.transition(WorkflowStatus.HANDED_OFF)

    assert workflow.status == WorkflowStatus.HANDED_OFF


def test_workflow_can_transition_to_approval(workflow):
    workflow.transition(WorkflowStatus.RUNNING)
    workflow.transition(WorkflowStatus.AWAITING_APPROVAL)

    assert workflow.status == WorkflowStatus.AWAITING_APPROVAL


def test_workflow_can_resume_after_approval(workflow):
    workflow.transition(WorkflowStatus.RUNNING)
    workflow.transition(WorkflowStatus.AWAITING_APPROVAL)
    workflow.transition(WorkflowStatus.RUNNING)

    assert workflow.status == WorkflowStatus.RUNNING


def test_workflow_can_transition_to_review(workflow):
    workflow.transition(WorkflowStatus.RUNNING)
    workflow.transition(WorkflowStatus.AWAITING_REVIEW)

    assert workflow.status == WorkflowStatus.AWAITING_REVIEW


def test_workflow_can_resume_after_review(workflow):
    workflow.transition(WorkflowStatus.RUNNING)
    workflow.transition(WorkflowStatus.AWAITING_REVIEW)
    workflow.transition(WorkflowStatus.RUNNING)

    assert workflow.status == WorkflowStatus.RUNNING


def test_review_workflow_cannot_complete_directly(workflow):
    workflow.transition(WorkflowStatus.RUNNING)
    workflow.transition(WorkflowStatus.AWAITING_REVIEW)

    with pytest.raises(ValueError):
        workflow.transition(WorkflowStatus.COMPLETED)
