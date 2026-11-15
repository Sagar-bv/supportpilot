from dataclasses import dataclass, field
from enum import Enum

from app.agents.base import AgentResult, AgentStatus


class WorkflowStatus(str, Enum):
    RECEIVED = "received"
    RUNNING = "running"
    AWAITING_APPROVAL = "awaiting_approval"
    AWAITING_REVIEW = "awaiting_review"
    COMPLETED = "completed"
    FAILED = "failed"
    HANDED_OFF = "handed_off"


ALLOWED_TRANSITIONS = {
    WorkflowStatus.RECEIVED: {
        WorkflowStatus.RUNNING,
        WorkflowStatus.FAILED,
    },
    WorkflowStatus.RUNNING: {
        WorkflowStatus.AWAITING_APPROVAL,
        WorkflowStatus.AWAITING_REVIEW,
        WorkflowStatus.COMPLETED,
        WorkflowStatus.FAILED,
        WorkflowStatus.HANDED_OFF,
    },
    WorkflowStatus.AWAITING_APPROVAL: {
        WorkflowStatus.RUNNING,
        WorkflowStatus.FAILED,
        WorkflowStatus.HANDED_OFF,
    },
    WorkflowStatus.AWAITING_REVIEW: {
        WorkflowStatus.RUNNING,
        WorkflowStatus.FAILED,
        WorkflowStatus.HANDED_OFF,
    },
    WorkflowStatus.COMPLETED: set(),
    WorkflowStatus.FAILED: set(),
    WorkflowStatus.HANDED_OFF: set(),
}


@dataclass(slots=True)
class WorkflowState:
    """
    Tracks one agent workflow execution.
    """

    workflow_id: str
    status: WorkflowStatus = WorkflowStatus.RECEIVED
    current_agent: str | None = None
    completed_agents: list[str] = field(default_factory=list)
    agent_results: list[AgentResult] = field(default_factory=list)
    failure_code: str | None = None

    def transition(self, new_status: WorkflowStatus) -> None:
        allowed = ALLOWED_TRANSITIONS[self.status]

        if new_status not in allowed:
            raise ValueError(
                f"Invalid workflow transition: "
                f"{self.status.value} -> {new_status.value}"
            )

        self.status = new_status

    def record_result(self, result: AgentResult) -> None:
        if self.status != WorkflowStatus.RUNNING:
            raise RuntimeError(
                "Agent results can only be recorded while workflow is running"
            )

        self.agent_results.append(result)
        self.current_agent = result.agent_name

        if result.status == AgentStatus.SUCCESS:
            if result.agent_name not in self.completed_agents:
                self.completed_agents.append(result.agent_name)

        elif result.status == AgentStatus.FAILURE:
            self.failure_code = result.error_code
