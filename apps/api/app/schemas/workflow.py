from typing import Any
from uuid import UUID
from datetime import datetime

from pydantic import BaseModel, Field
from app.orchestration.workflow_state import WorkflowStatus
from pydantic import BaseModel, Field, model_validator


class WorkflowExecuteRequest(BaseModel):
    message: str = Field(min_length=3, max_length=2000)
    customer_id: int | None = Field(default=None, gt=0)
    ticket_id: int | None = Field(default=None, gt=0)

    @model_validator(mode="after")
    def validate_lookup_identifier(self):
        if (
            self.customer_id is not None
            and self.ticket_id is not None
        ):
            raise ValueError(
                "Provide either customer_id or ticket_id, not both"
            )

        return self


class WorkflowExecuteResponse(BaseModel):
    workflow_id: str
    status: WorkflowStatus
    current_agent: str | None = None
    completed_agents: list[str] = Field(default_factory=list)
    answer: str | None = None
    citations: list[dict[str, Any]] = Field(default_factory=list)
    failure_code: str | None = None


class WorkflowHistoryItem(BaseModel):
    workflow_id: UUID
    request_id: UUID
    status: WorkflowStatus
    current_agent: str | None = None
    failure_code: str | None = None
    created_at: datetime
    started_at: datetime | None = None
    completed_at: datetime | None = None


class WorkflowHistoryResponse(BaseModel):
    items: list[WorkflowHistoryItem]
    total: int
    limit: int
    offset: int


class AgentExecutionHistoryItem(BaseModel):
    execution_order: int
    agent_name: str
    status: str
    error_code: str | None = None
    duration_ms: int | None = None
    created_at: datetime
    started_at: datetime | None = None
    completed_at: datetime | None = None


class WorkflowDetailResponse(WorkflowHistoryItem):
    initiated_by: int
    agent_executions: list[AgentExecutionHistoryItem] = Field(
        default_factory=list
    )


class AgentExecutionHistoryResponse(BaseModel):
    workflow_id: UUID
    items: list[AgentExecutionHistoryItem] = Field(
        default_factory=list
    )
    total: int
