from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from app.orchestration.execution_context import ExecutionContext


class AgentStatus(str, Enum):
    SUCCESS = "success"
    FAILURE = "failure"
    NEEDS_REVIEW = "needs_review"
    HANDOFF = "handoff"


@dataclass(slots=True)
class AgentResult:
    """
    Standardized result returned by every SupportPilot agent.
    """

    agent_name: str
    status: AgentStatus
    output: dict[str, Any] = field(default_factory=dict)
    citations: list[dict[str, Any]] = field(default_factory=list)
    error_code: str | None = None
    retryable: bool = False
    metadata: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def success(
        cls,
        agent_name: str,
        output: dict[str, Any],
        citations: list[dict[str, Any]] | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> "AgentResult":
        return cls(
            agent_name=agent_name,
            status=AgentStatus.SUCCESS,
            output=output,
            citations=citations or [],
            metadata=metadata or {},
        )

    @classmethod
    def failure(
        cls,
        agent_name: str,
        error_code: str,
        retryable: bool = False,
    ) -> "AgentResult":
        return cls(
            agent_name=agent_name,
            status=AgentStatus.FAILURE,
            error_code=error_code,
            retryable=retryable,
        )


class BaseAgent(ABC):
    """
    Abstract contract for all SupportPilot agents.

    Agents receive trusted execution context separately from task data.
    """

    name: str

    @abstractmethod
    def run(
        self,
        context: ExecutionContext,
        task: dict[str, Any],
    ) -> AgentResult:
        """
        Execute an agent task and return a standardized result.

        Implementations must enforce their own tool permissions and
        must not trust tenant identifiers supplied in task data.
        """
        raise NotImplementedError
