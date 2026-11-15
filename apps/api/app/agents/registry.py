from app.agents.base import BaseAgent


class AgentRegistryError(Exception):
    """Base exception for agent registry errors."""


class AgentNotFoundError(AgentRegistryError):
    """Raised when an agent is not registered."""


class DuplicateAgentError(AgentRegistryError):
    """Raised when an agent name is already registered."""


class InvalidAgentError(AgentRegistryError):
    """Raised when an invalid agent implementation is registered."""


class AgentRegistry:
    """
    Central registry for SupportPilot specialist agents.

    The registry manages agent discovery, not agent execution or
    tool authorization.
    """

    def __init__(self) -> None:
        self._agents: dict[str, BaseAgent] = {}

    def register(self, agent: BaseAgent) -> None:
        if not isinstance(agent, BaseAgent):
            raise InvalidAgentError(
                "Registered agents must implement BaseAgent"
            )

        name = getattr(agent, "name", None)

        if (
            not isinstance(name, str)
            or not name.strip()
            or name != name.strip()
        ):
            raise InvalidAgentError("Agent name must be a non-empty string")

        if name in self._agents:
            raise DuplicateAgentError(
                f"Agent '{name}' is already registered"
            )

        self._agents[name] = agent

    def get(self, name: str) -> BaseAgent:
        if not isinstance(name, str) or not name.strip():
            raise AgentNotFoundError("Invalid agent name")

        agent = self._agents.get(name)

        if agent is None:
            raise AgentNotFoundError(
                f"Agent '{name}' is not registered"
            )

        return agent

    def list_agents(self) -> list[str]:
        """Return registered agent names in registration order."""
        return list(self._agents)

    def has_agent(self, name: str) -> bool:
        return isinstance(name, str) and name in self._agents
