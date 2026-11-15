import logging
from typing import Any

from app.agents.base import AgentResult, BaseAgent
from app.orchestration.execution_context import ExecutionContext
from app.services.classification_generation import (
    ClassificationOutputError,
    generate_classification,
)


logger = logging.getLogger(__name__)

AGENT_NAME = "classification_agent"


class ClassificationAgent(BaseAgent):
    """
    Classifies customer requests and recommends a specialist agent.

    This agent performs classification only. It has no tool registry
    and cannot execute support operations or mutate customer records.
    The Supervisor is responsible for final routing decisions.
    """

    name = AGENT_NAME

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
            result = generate_classification(message)

            classification = result.get("classification")

            if classification is None:
                return AgentResult.failure(
                    AGENT_NAME,
                    error_code="invalid_classification_result",
                )

            return AgentResult.success(
                agent_name=AGENT_NAME,
                output={
                    "classification": classification.model_dump(),
                },
                metadata={
                    "provider": result.get("provider"),
                    "model": result.get("model"),
                    "latency_ms": result.get("latency_ms"),
                },
            )

        except ClassificationOutputError:
            logger.warning(
                "Classification output validation failed: request_id=%s",
                context.request_id,
            )
            return AgentResult.failure(
                AGENT_NAME,
                error_code="invalid_classification_output",
            )

        except (ValueError, RuntimeError):
            logger.warning(
                "Classification generation failed: request_id=%s",
                context.request_id,
            )
            return AgentResult.failure(
                AGENT_NAME,
                error_code="classification_generation_failed",
            )

        except Exception as exc:
            logger.error(
                "Unexpected classification agent failure: "
                "exception=%s request_id=%s",
                type(exc).__name__,
                context.request_id,
            )
            return AgentResult.failure(
                AGENT_NAME,
                error_code="classification_agent_internal_error",
            )
