
import logging
from datetime import datetime, timezone
from time import perf_counter
from uuid import UUID, uuid4

from sqlalchemy.orm import Session

from app.agents.base import AgentResult, AgentStatus
from app.agents.registry import AgentNotFoundError, AgentRegistry
from app.models.agent_execution import AgentExecution
from app.models.workflow_execution import WorkflowExecution
from app.orchestration.execution_context import ExecutionContext
from app.orchestration.workflow_state import (
    WorkflowState,
    WorkflowStatus,
)


logger = logging.getLogger(__name__)

SUPERVISOR_AGENT_NAME = "supervisor_agent"
RAG_AGENT_NAME = "rag_agent"
CUSTOMER_AGENT_NAME = "customer_agent"

SUPPORTED_ROUTES = {
    RAG_AGENT_NAME,
    CUSTOMER_AGENT_NAME,
}


class WorkflowOrchestrator:
    """
    Coordinates agent execution, manages workflow lifecycle,
    and persists workflow execution history.
    """

    def __init__(
        self,
        registry: AgentRegistry,
        db: Session | None = None,
    ) -> None:
        self.registry = registry
        self.db = db

    def _start_persistence(
        self,
        workflow: WorkflowState,
        context: ExecutionContext,
    ) -> int | None:
        if self.db is None:
            return None

        execution = WorkflowExecution(
            workflow_id=UUID(workflow.workflow_id),
            request_id=context.request_id,
            tenant_id=context.tenant_id,
            initiated_by=context.user_id,
            status=WorkflowStatus.RUNNING.value,
            started_at=datetime.now(timezone.utc),
        )

        try:
            self.db.add(execution)
            self.db.commit()
            self.db.refresh(execution)
            return execution.id
        except Exception:
            self.db.rollback()
            logger.exception(
                "Failed to create workflow execution record: request_id=%s",
                context.request_id,
            )
            raise

    def _record_agent_execution(
        self,
        workflow_execution_id: int | None,
        execution_order: int,
        agent_name: str,
        status: str,
        error_code: str | None,
        duration_ms: int,
        started_at: datetime,
        completed_at: datetime,
        metadata: dict | None = None,
    ) -> None:
        if self.db is None or workflow_execution_id is None:
            return

        execution = AgentExecution(
            workflow_execution_id=workflow_execution_id,
            execution_order=execution_order,
            agent_name=agent_name,
            status=status,
            error_code=error_code,
            duration_ms=max(duration_ms, 0),
            started_at=started_at,
            completed_at=completed_at,
            metadata_=metadata,
        )

        self.db.add(execution)
        self.db.flush()

    def _execute_agent(
        self,
        agent,
        context: ExecutionContext,
        task: dict,
        workflow_execution_id: int | None,
        execution_order: int,
    ) -> AgentResult:
        started_at = datetime.now(timezone.utc)
        started_counter = perf_counter()

        try:
            result = agent.run(context, task)
        except Exception:
            completed_at = datetime.now(timezone.utc)
            duration_ms = round(
                (perf_counter() - started_counter) * 1000
            )

            self._record_agent_execution(
                workflow_execution_id=workflow_execution_id,
                execution_order=execution_order,
                agent_name=agent.name,
                status=AgentStatus.FAILURE.value,
                error_code="agent_execution_failed",
                duration_ms=duration_ms,
                started_at=started_at,
                completed_at=completed_at,
            )
            raise

        completed_at = datetime.now(timezone.utc)
        duration_ms = round(
            (perf_counter() - started_counter) * 1000
        )

        if not isinstance(result, AgentResult):
            self._record_agent_execution(
                workflow_execution_id=workflow_execution_id,
                execution_order=execution_order,
                agent_name=agent.name,
                status=AgentStatus.FAILURE.value,
                error_code="invalid_agent_result",
                duration_ms=duration_ms,
                started_at=started_at,
                completed_at=completed_at,
            )
            return result

        safe_metadata = {
            "retryable": result.retryable,
        }

        self._record_agent_execution(
            workflow_execution_id=workflow_execution_id,
            execution_order=execution_order,
            agent_name=agent.name,
            status=result.status.value,
            error_code=result.error_code,
            duration_ms=duration_ms,
            started_at=started_at,
            completed_at=completed_at,
            metadata=safe_metadata,
        )

        return result

    def _finalize_persistence(
        self,
        workflow_execution_id: int | None,
        workflow: WorkflowState,
    ) -> None:
        if self.db is None or workflow_execution_id is None:
            return

        try:
            execution = self.db.get(
                WorkflowExecution,
                workflow_execution_id,
            )

            if execution is None:
                raise RuntimeError(
                    "Workflow execution record disappeared"
                )

            execution.status = workflow.status.value
            execution.current_agent = workflow.current_agent
            execution.failure_code = workflow.failure_code
            execution.completed_at = datetime.now(timezone.utc)

            self.db.commit()

        except Exception:
            self.db.rollback()
            logger.exception(
                "Failed to finalize workflow execution: workflow_id=%s",
                workflow.workflow_id,
            )
            raise

    def _record_failure(
        self,
        workflow: WorkflowState,
        agent_name: str,
        error_code: str,
    ) -> WorkflowState:
        result = AgentResult.failure(
            agent_name=agent_name,
            error_code=error_code,
        )

        workflow.record_result(result)
        workflow.transition(WorkflowStatus.FAILED)

        return workflow

    def _handle_result(
        self,
        workflow: WorkflowState,
        result: AgentResult,
    ) -> WorkflowState:
        workflow.record_result(result)

        if result.status == AgentStatus.SUCCESS:
            workflow.transition(WorkflowStatus.COMPLETED)

        elif result.status == AgentStatus.FAILURE:
            workflow.transition(WorkflowStatus.FAILED)

        elif result.status == AgentStatus.NEEDS_REVIEW:
            workflow.transition(WorkflowStatus.AWAITING_REVIEW)

        elif result.status == AgentStatus.HANDOFF:
            handoff_id = result.output.get("handoff_id")
            handoff_confirmed = result.output.get(
                "handoff_confirmed"
            )

            if (
                result.agent_name != "escalation_agent"
                or handoff_confirmed is not True
                or not isinstance(handoff_id, str)
                or not handoff_id.strip()
            ):
                workflow.transition(
                    WorkflowStatus.AWAITING_REVIEW
                )
            else:
                workflow.transition(WorkflowStatus.HANDED_OFF)

        else:
            workflow.failure_code = "unsupported_agent_outcome"
            workflow.transition(WorkflowStatus.FAILED)

        return workflow

    def run(
        self,
        context: ExecutionContext,
        message: str,
    ) -> WorkflowState:
        workflow = WorkflowState(
            workflow_id=str(uuid4())
        )

        workflow.transition(WorkflowStatus.RUNNING)

        workflow_execution_id = self._start_persistence(
            workflow,
            context,
        )

        try:
            self._run_agents(
                workflow=workflow,
                context=context,
                message=message,
                workflow_execution_id=workflow_execution_id,
            )

        except Exception:
            if workflow.status == WorkflowStatus.RUNNING:
                workflow.failure_code = (
                    "unexpected_orchestration_failure"
                )
                workflow.transition(WorkflowStatus.FAILED)

            self._finalize_persistence(
                workflow_execution_id,
                workflow,
            )
            raise

        self._finalize_persistence(
            workflow_execution_id,
            workflow,
        )

        return workflow

    def _run_agents(
        self,
        workflow: WorkflowState,
        context: ExecutionContext,
        message: str,
        workflow_execution_id: int | None,
    ) -> None:
        try:
            supervisor = self.registry.get(
                SUPERVISOR_AGENT_NAME
            )
        except AgentNotFoundError:
            self._record_failure(
                workflow,
                SUPERVISOR_AGENT_NAME,
                "supervisor_agent_unavailable",
            )
            return

        try:
            supervisor_result = self._execute_agent(
                agent=supervisor,
                context=context,
                task={"message": message},
                workflow_execution_id=workflow_execution_id,
                execution_order=1,
            )
        except Exception as exc:
            logger.error(
                "Supervisor execution failed: exception=%s request_id=%s",
                type(exc).__name__,
                context.request_id,
            )
            self._record_failure(
                workflow,
                SUPERVISOR_AGENT_NAME,
                "supervisor_execution_failed",
            )
            return

        if not isinstance(supervisor_result, AgentResult):
            self._record_failure(
                workflow,
                SUPERVISOR_AGENT_NAME,
                "invalid_supervisor_result",
            )
            return

        if supervisor_result.agent_name != SUPERVISOR_AGENT_NAME:
            self._record_failure(
                workflow,
                SUPERVISOR_AGENT_NAME,
                "invalid_supervisor_identity",
            )
            return

        workflow.record_result(supervisor_result)

        if supervisor_result.status == AgentStatus.FAILURE:
            workflow.transition(WorkflowStatus.FAILED)
            return

        if supervisor_result.status == AgentStatus.NEEDS_REVIEW:
            workflow.transition(WorkflowStatus.AWAITING_REVIEW)
            return

        if supervisor_result.status != AgentStatus.SUCCESS:
            self._record_failure(
                workflow,
                SUPERVISOR_AGENT_NAME,
                "unsupported_supervisor_outcome",
            )
            return

        intended_agent = supervisor_result.output.get(
            "intended_agent"
        )

        if not isinstance(intended_agent, str) or not intended_agent:
            self._record_failure(
                workflow,
                SUPERVISOR_AGENT_NAME,
                "invalid_routing_decision",
            )
            return

        if intended_agent not in SUPPORTED_ROUTES:
            workflow.transition(WorkflowStatus.AWAITING_REVIEW)
            return

        try:
            specialist = self.registry.get(intended_agent)
        except AgentNotFoundError:
            workflow.transition(WorkflowStatus.AWAITING_REVIEW)
            return

        specialist_task = {
            "query": message,
        }

        try:
            specialist_result = self._execute_agent(
                agent=specialist,
                context=context,
                task=specialist_task,
                workflow_execution_id=workflow_execution_id,
                execution_order=2,
            )
        except Exception as exc:
            logger.error(
                "Specialist execution failed: agent=%s exception=%s request_id=%s",
                intended_agent,
                type(exc).__name__,
                context.request_id,
            )
            self._record_failure(
                workflow,
                intended_agent,
                "specialist_execution_failed",
            )
            return

        if not isinstance(specialist_result, AgentResult):
            self._record_failure(
                workflow,
                intended_agent,
                "invalid_specialist_result",
            )
            return

        if specialist_result.agent_name != intended_agent:
            self._record_failure(
                workflow,
                intended_agent,
                "invalid_specialist_identity",
            )
            return

        self._handle_result(
            workflow,
            specialist_result,
        )
