import logging
import re

from dataclasses import dataclass
from enum import Enum
from typing import Any, Callable

from app.orchestration.execution_context import ExecutionContext


logger = logging.getLogger(__name__)


class ToolPermission(str, Enum):
    READ_KNOWLEDGE = "read_knowledge"
    READ_CUSTOMER = "read_customer"
    READ_TICKET = "read_ticket"
    UPDATE_TICKET = "update_ticket"
    CREATE_TICKET = "create_ticket"
    ESCALATE_TICKET = "escalate_ticket"


class ToolRegistryError(Exception):
    """Base exception for Tool Registry errors."""


class ToolNotFoundError(ToolRegistryError):
    """Raised when an agent requests an unregistered tool."""


class ToolAuthorizationError(ToolRegistryError):
    """Raised when an agent or user is not authorized."""


class ToolExecutionError(ToolRegistryError):
    """Raised when an approved tool fails during execution."""


ToolHandler = Callable[
    [ExecutionContext, dict[str, Any]],
    Any,
]


@dataclass(frozen=True, slots=True)
class ToolDefinition:
    name: str
    description: str
    permission: ToolPermission
    allowed_agents: frozenset[str]
    handler: ToolHandler


# Explicit role-based permission policy.
# New permissions must be deliberately added here.
ROLE_PERMISSIONS: dict[str, frozenset[ToolPermission]] = {
    "agent": frozenset({
        ToolPermission.READ_KNOWLEDGE,
        ToolPermission.READ_CUSTOMER,
        ToolPermission.READ_TICKET,
        ToolPermission.UPDATE_TICKET,
        ToolPermission.CREATE_TICKET,
        ToolPermission.ESCALATE_TICKET,
    }),
    "admin": frozenset(ToolPermission),
}


class ToolRegistry:
    """
    Central registry for approved agent tools.

    Agents can execute only registered tools, and every invocation
    must pass both agent-level and authenticated-user authorization.
    """

    def __init__(self) -> None:
        self._tools: dict[str, ToolDefinition] = {}

    def register(self, definition: ToolDefinition) -> None:
        if not re.fullmatch(r"[a-z][a-z0-9_]{1,63}", definition.name):
            raise ValueError("Invalid tool name")

        if not definition.description.strip():
            raise ValueError("Tool description cannot be empty")

        if not definition.allowed_agents:
            raise ValueError("At least one allowed agent is required")

        if definition.name in self._tools:
            raise ValueError(
                f"Tool '{definition.name}' is already registered"
            )

        self._tools[definition.name] = definition

    def get_tool(self, name: str) -> ToolDefinition:
        definition = self._tools.get(name)

        if definition is None:
            raise ToolNotFoundError("Requested tool is not registered")

        return definition

    def list_tools_for_agent(
        self,
        agent_name: str,
        context: ExecutionContext,
    ) -> list[dict[str, str]]:
        """
        Return only tools the agent and authenticated user may access.
        """

        available = []

        user_permissions = ROLE_PERMISSIONS.get(
            context.user_role,
            frozenset(),
        )

        for definition in self._tools.values():
            if agent_name not in definition.allowed_agents:
                continue

            if definition.permission not in user_permissions:
                continue

            available.append({
                "name": definition.name,
                "description": definition.description,
            })

        return available

    def execute(
        self,
        name: str,
        agent_name: str,
        context: ExecutionContext,
        arguments: dict[str, Any],
    ) -> Any:
        """
        Execute one registered tool after authorization checks.

        The handler receives trusted context separately from arguments.
        """

        definition = self.get_tool(name)

        if agent_name not in definition.allowed_agents:
            raise ToolAuthorizationError(
                "This agent is not permitted to use the requested tool"
            )

        user_permissions = ROLE_PERMISSIONS.get(
            context.user_role,
            frozenset(),
        )

        if definition.permission not in user_permissions:
            raise ToolAuthorizationError(
                "The authenticated user is not permitted to use this tool"
            )

        if not isinstance(arguments, dict):
            raise ValueError("Tool arguments must be a dictionary")

        try:
            return definition.handler(context, arguments)

        except ToolRegistryError:
            raise

        except Exception as exc:
            logger.exception(
                "Registered tool execution failed: tool=%s agent=%s "
                "request_id=%s",
                name,
                agent_name,
                context.request_id,
            )

            raise ToolExecutionError(
                "The requested tool could not complete its operation"
            ) from exc
