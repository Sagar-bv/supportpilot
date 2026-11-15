import logging
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.agents.base import AgentStatus
from app.core.dependencies import get_current_user
from app.core.orchestration_dependencies import get_workflow_orchestrator
from app.db.dependencies import get_db
from app.models.user import User
from app.models.workflow_execution import WorkflowExecution
from app.orchestration.execution_context import ExecutionContext
from app.orchestration.orchestrator import WorkflowOrchestrator
from app.orchestration.workflow_state import WorkflowStatus
from app.schemas.workflow import (
    WorkflowExecuteRequest,
    WorkflowExecuteResponse,
    WorkflowHistoryItem,
    WorkflowHistoryResponse,
)

from app.models.agent_execution import AgentExecution
from app.schemas.workflow import (
    AgentExecutionHistoryItem,
    WorkflowDetailResponse,
)
from app.schemas.workflow import (
    AgentExecutionHistoryItem,
    AgentExecutionHistoryResponse,
    WorkflowDetailResponse,
    WorkflowExecuteRequest,
    WorkflowExecuteResponse,
    WorkflowHistoryItem,
    WorkflowHistoryResponse,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/workflows", tags=["Workflows"])


def require_admin(current_user: User) -> None:
    if current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrator permission required",
        )


@router.get(
    "",
    response_model=WorkflowHistoryResponse,
)
def list_workflows(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    workflow_status: WorkflowStatus | None = Query(
        default=None, alias="status"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> WorkflowHistoryResponse:
    require_admin(current_user)

    filters = [
        WorkflowExecution.tenant_id == current_user.tenant_id,
    ]

    if workflow_status is not None:
        filters.append(
            WorkflowExecution.status == workflow_status.value
        )

    count_statement = (
        select(func.count())
        .select_from(WorkflowExecution)
        .where(*filters)
    )

    total = db.scalar(count_statement) or 0

    statement = (
        select(WorkflowExecution)
        .where(*filters)
        .order_by(
            WorkflowExecution.created_at.desc(),
            WorkflowExecution.id.desc(),
        )
        .limit(limit)
        .offset(offset)
    )

    workflows = db.scalars(statement).all()

    return WorkflowHistoryResponse(
        items=[
            WorkflowHistoryItem(
                workflow_id=workflow.workflow_id,
                request_id=workflow.request_id,
                status=workflow.status,
                current_agent=workflow.current_agent,
                failure_code=workflow.failure_code,
                created_at=workflow.created_at,
                started_at=workflow.started_at,
                completed_at=workflow.completed_at,
            )
            for workflow in workflows
        ],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/{workflow_id}",
    response_model=WorkflowDetailResponse,
)
def get_workflow(
    workflow_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> WorkflowDetailResponse:
    require_admin(current_user)

    statement = select(WorkflowExecution).where(
        WorkflowExecution.workflow_id == workflow_id,
        WorkflowExecution.tenant_id == current_user.tenant_id,
    )

    workflow = db.scalar(statement)

    if workflow is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Workflow not found",
        )

    agent_statement = (
        select(AgentExecution)
        .where(
            AgentExecution.workflow_execution_id == workflow.id,
        )
        .order_by(AgentExecution.execution_order.asc())
    )

    agent_executions = db.scalars(agent_statement).all()

    return WorkflowDetailResponse(
        workflow_id=workflow.workflow_id,
        request_id=workflow.request_id,
        status=workflow.status,
        current_agent=workflow.current_agent,
        failure_code=workflow.failure_code,
        created_at=workflow.created_at,
        started_at=workflow.started_at,
        completed_at=workflow.completed_at,
        initiated_by=workflow.initiated_by,
        agent_executions=[
            AgentExecutionHistoryItem(
                execution_order=execution.execution_order,
                agent_name=execution.agent_name,
                status=execution.status,
                error_code=execution.error_code,
                duration_ms=execution.duration_ms,
                created_at=execution.created_at,
                started_at=execution.started_at,
                completed_at=execution.completed_at,
            )
            for execution in agent_executions
        ],
    )


@router.get(
    "/{workflow_id}/executions",
    response_model=AgentExecutionHistoryResponse,
)
def list_agent_executions(
    workflow_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AgentExecutionHistoryResponse:
    require_admin(current_user)

    # Verify that the workflow belongs to the authenticated tenant.
    workflow_statement = select(WorkflowExecution).where(
        WorkflowExecution.workflow_id == workflow_id,
        WorkflowExecution.tenant_id == current_user.tenant_id,
    )

    workflow = db.scalar(workflow_statement)

    if workflow is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Workflow not found",
        )

    # Retrieve agent executions in their actual execution order.
    execution_statement = (
        select(AgentExecution)
        .where(
            AgentExecution.workflow_execution_id == workflow.id,
        )
        .order_by(AgentExecution.execution_order.asc())
    )

    executions = db.scalars(execution_statement).all()

    return AgentExecutionHistoryResponse(
        workflow_id=workflow.workflow_id,
        items=[
            AgentExecutionHistoryItem(
                execution_order=execution.execution_order,
                agent_name=execution.agent_name,
                status=execution.status,
                error_code=execution.error_code,
                duration_ms=execution.duration_ms,
                created_at=execution.created_at,
                started_at=execution.started_at,
                completed_at=execution.completed_at,
            )
            for execution in executions
        ],
        total=len(executions),
    )


@router.post(
    "/execute",
    response_model=WorkflowExecuteResponse,
    status_code=status.HTTP_200_OK,
)
def execute_workflow(
    payload: WorkflowExecuteRequest,
    current_user: User = Depends(get_current_user),
    orchestrator: WorkflowOrchestrator = Depends(get_workflow_orchestrator),
) -> WorkflowExecuteResponse:
    context = ExecutionContext.from_user(
        current_user,
        customer_id=payload.customer_id,
        ticket_id=payload.ticket_id,
    )

    try:
        workflow = orchestrator.run(
            context=context,
            message=payload.message.strip(),
        )
    except Exception:
        logger.exception(
            "Workflow execution failed unexpectedly for request_id=%s",
            context.request_id,
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Workflow execution failed unexpectedly.",
        )

    answer = None
    citations = []

    response_agent_names = (
        "rag_agent",
        "customer_agent",
    )

    specialist_result = next(
        (
            result
            for result in workflow.agent_results
            if result.agent_name in response_agent_names
        ),
        None,
    )

    if (
        specialist_result is not None
        and specialist_result.status == AgentStatus.SUCCESS
    ):
        answer = specialist_result.output.get("answer")
        citations = specialist_result.citations

    return WorkflowExecuteResponse(
        workflow_id=workflow.workflow_id,
        status=workflow.status,
        current_agent=workflow.current_agent,
        completed_agents=workflow.completed_agents,
        answer=answer,
        citations=citations,
        failure_code=workflow.failure_code,
    )
