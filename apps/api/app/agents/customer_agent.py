import logging
from typing import Any

from app.agents.base import AgentResult, AgentStatus, BaseAgent
from app.orchestration.execution_context import ExecutionContext
from app.tools.registry import (
    ToolAuthorizationError,
    ToolNotFoundError,
    ToolRegistry,
    ToolRegistryError,
)


logger = logging.getLogger(__name__)

AGENT_NAME = "customer_agent"


class CustomerAgent(BaseAgent):
    """
    Retrieves customer information using tenant-scoped tools.

    Customer identity comes from ExecutionContext, never from
    natural-language task input.
    """

    name = AGENT_NAME

    def __init__(self, registry: ToolRegistry) -> None:
        self.registry = registry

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

        if set(task) != {"query"}:
            return AgentResult.failure(
                AGENT_NAME,
                error_code="unsupported_task_field",
            )

        query = task.get("query")

        if not isinstance(query, str):
            return AgentResult.failure(
                AGENT_NAME,
                error_code="invalid_query",
            )

        query = query.strip()

        if not 3 <= len(query) <= 2000:
            return AgentResult.failure(
                AGENT_NAME,
                error_code="invalid_query",
            )

        if context.customer_id is None and context.ticket_id is None:
            return AgentResult(
                agent_name=AGENT_NAME,
                status=AgentStatus.NEEDS_REVIEW,
                output={
                    "answer": (
                        "I need a customer ID or ticket ID to retrieve "
                        "customer information."
                    )
                },
                error_code="customer_identifier_required",
            )

        try:
            if context.customer_id is not None:
                result = self.registry.execute(
                    name="lookup_customer",
                    agent_name=AGENT_NAME,
                    context=context,
                    arguments={
                        "customer_id": context.customer_id,
                    },
                )

                if not isinstance(result, dict):
                    return AgentResult.failure(
                        AGENT_NAME,
                        error_code="invalid_customer_result",
                    )

                if result.get("found") is not True:
                    return AgentResult.success(
                        agent_name=AGENT_NAME,
                        output={
                            "found": False,
                            "customer": None,
                            "answer": (
                                "I couldn't find that customer record "
                                "in your organization."
                            ),
                        },
                    )

                customer = result.get("customer")

            else:
                result = self.registry.execute(
                    name="lookup_ticket",
                    agent_name=AGENT_NAME,
                    context=context,
                    arguments={
                        "ticket_id": context.ticket_id,
                    },
                )

                if not isinstance(result, dict):
                    return AgentResult.failure(
                        AGENT_NAME,
                        error_code="invalid_ticket_result",
                    )

                if result.get("found") is not True:
                    return AgentResult.success(
                        agent_name=AGENT_NAME,
                        output={
                            "found": False,
                            "customer": None,
                            "answer": (
                                "I couldn't find that ticket in "
                                "your organization."
                            ),
                        },
                    )

                ticket = result.get("ticket")

                if not isinstance(ticket, dict):
                    return AgentResult.failure(
                        AGENT_NAME,
                        error_code="invalid_ticket_result",
                    )

                customer = ticket.get("customer")

            if (
                not isinstance(customer, dict)
                or not isinstance(customer.get("id"), int)
                or not isinstance(customer.get("name"), str)
                or not isinstance(customer.get("email"), str)
            ):
                return AgentResult.failure(
                    AGENT_NAME,
                    error_code="invalid_customer_result",
                )

            answer = (
                f"Customer name: {customer['name']}\n"
                f"Customer email: {customer['email']}"
            )

            return AgentResult.success(
                agent_name=AGENT_NAME,
                output={
                    "found": True,
                    "customer": customer,
                    "answer": answer,
                },
                metadata={
                    "lookup_method": (
                        "customer_id"
                        if context.customer_id is not None
                        else "ticket_id"
                    )
                },
            )

        except ToolAuthorizationError:
            return AgentResult.failure(
                AGENT_NAME,
                error_code="tool_not_authorized",
            )

        except ToolNotFoundError:
            return AgentResult.failure(
                AGENT_NAME,
                error_code="customer_tool_unavailable",
            )

        except ToolRegistryError:
            logger.warning(
                "Customer tool execution failed: request_id=%s",
                context.request_id,
            )
            return AgentResult.failure(
                AGENT_NAME,
                error_code="customer_lookup_failed",
                retryable=True,
            )

        except Exception as exc:
            logger.error(
                "Unexpected Customer Agent failure: exception=%s "
                "request_id=%s",
                type(exc).__name__,
                context.request_id,
            )
            return AgentResult.failure(
                AGENT_NAME,
                error_code="customer_agent_internal_error",
            )
