import logging
from typing import Any

from pydantic import ValidationError

from app.agents.base import AgentResult, AgentStatus, BaseAgent
from app.agents.registry import AgentNotFoundError, AgentRegistry
from app.orchestration.execution_context import ExecutionContext
from app.schemas.classification import ClassificationOutput


logger = logging.getLogger(__name__)

AGENT_NAME = "supervisor_agent"
CLASSIFICATION_AGENT_NAME = "classification_agent"

MINIMUM_ROUTING_CONFIDENCE = 0.65

INTENT_ROUTES = {
    "knowledge_question": "rag_agent",
    "customer_information": "customer_agent",
    "ticket_update": "resolution_agent",
    "resolution_request": "resolution_agent",
    "human_assistance": "escalation_agent",
}


class SupervisorAgent(BaseAgent):
    """
    Classifies incoming requests and makes safe routing decisions.

    The Supervisor does not execute specialist tools or perform
    ticket mutations. Actual delegation belongs to the orchestrator.
    """

    name = AGENT_NAME

    def __init__(self, registry: AgentRegistry) -> None:
        self.registry = registry

    def _needs_review(
        self,
        output: dict[str, Any],
        reason: str,
    ) -> AgentResult:
        return AgentResult(
            agent_name=AGENT_NAME,
            status=AgentStatus.NEEDS_REVIEW,
            output={
                **output,
                "decision": "needs_review",
                "review_reason": reason,
            },
        )

    def run(
        self,
        context: ExecutionContext,
        task: dict[str, Any],
    ) -> AgentResult:

        if not isinstance(task, dict):
            return AgentResult.failure(
                AGENT_NAME,
                error_code="invalid_task",
            )

        if set(task) != {"message"}:
            return AgentResult.failure(
                AGENT_NAME,
                error_code="unsupported_task_field",
            )

        message = task.get("message")

        if not isinstance(message, str):
            return AgentResult.failure(
                AGENT_NAME,
                error_code="invalid_message",
            )

        message = message.strip()

        if not 3 <= len(message) <= 2000:
            return AgentResult.failure(
                AGENT_NAME,
                error_code="invalid_message",
            )

        try:
            classifier = self.registry.get(
                CLASSIFICATION_AGENT_NAME
            )
        except AgentNotFoundError:
            logger.error(
                "Classification agent unavailable: request_id=%s",
                context.request_id,
            )
            return AgentResult.failure(
                AGENT_NAME,
                error_code="classification_agent_unavailable",
            )

        classification_result = classifier.run(
            context,
            {"message": message},
        )

        if classification_result.status != AgentStatus.SUCCESS:
            logger.warning(
                "Classification failed: error_code=%s request_id=%s",
                classification_result.error_code,
                context.request_id,
            )
            return AgentResult.failure(
                AGENT_NAME,
                error_code="classification_failed",
                retryable=classification_result.retryable,
            )

        raw_classification = classification_result.output.get(
            "classification"
        )

        try:
            classification = ClassificationOutput.model_validate(
                raw_classification
            )
        except (ValidationError, TypeError, ValueError):
            logger.warning(
                "Supervisor rejected invalid classification: request_id=%s",
                context.request_id,
            )
            return AgentResult.failure(
                AGENT_NAME,
                error_code="invalid_classification_result",
            )

        classification_data = classification.model_dump()

        if classification.confidence < MINIMUM_ROUTING_CONFIDENCE:
            return self._needs_review(
                {
                    "classification": classification_data,
                    "confidence_threshold": MINIMUM_ROUTING_CONFIDENCE,
                },
                "low_classification_confidence",
            )

        if classification.requires_human:
            intended_agent = "escalation_agent"

        elif classification.intent == "unclear":
            return self._needs_review(
                {"classification": classification_data},
                "unclear_customer_intent",
            )

        else:
            intended_agent = INTENT_ROUTES.get(
                classification.intent
            )

        if intended_agent is None:
            return AgentResult.failure(
                AGENT_NAME,
                error_code="unsupported_classification_intent",
            )

        if not self.registry.has_agent(intended_agent):
            return self._needs_review(
                {
                    "classification": classification_data,
                    "intended_agent": intended_agent,
                    "available_agents": self.registry.list_agents(),
                },
                "specialist_unavailable",
            )

        return AgentResult.success(
            agent_name=AGENT_NAME,
            output={
                "decision": "ready_for_delegation",
                "intended_agent": intended_agent,
                "classification": classification_data,
            },
            metadata={
                "classification_provider": (
                    classification_result.metadata.get("provider")
                ),
                "classification_model": (
                    classification_result.metadata.get("model")
                ),
                "classification_latency_ms": (
                    classification_result.metadata.get("latency_ms")
                ),
                "routing_policy": "intent_based",
            },
        )
