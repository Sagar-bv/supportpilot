import pytest

from app.agents.base import AgentResult, BaseAgent
from app.agents.rag_agent import RagAgent
from app.agents.registry import (
    AgentNotFoundError,
    AgentRegistry,
    DuplicateAgentError,
    InvalidAgentError,
)
from app.orchestration.execution_context import ExecutionContext


class FakeAgent(BaseAgent):
    name = "test_agent"

    def run(self, context: ExecutionContext, task: dict) -> AgentResult:
        return AgentResult.success(
            agent_name=self.name,
            output={"message": "Test completed"},
        )


def test_register_and_retrieve_agent():
    registry = AgentRegistry()
    agent = FakeAgent()

    registry.register(agent)

    assert registry.get("test_agent") is agent


def test_register_multiple_agents():
    registry = AgentRegistry()
    first = FakeAgent()
    second = RagAgent.__new__(RagAgent)
    second.name = "rag_agent"

    registry.register(first)
    registry.register(second)

    assert registry.list_agents() == ["test_agent", "rag_agent"]


def test_duplicate_agent_registration_is_rejected():
    registry = AgentRegistry()

    registry.register(FakeAgent())

    with pytest.raises(DuplicateAgentError):
        registry.register(FakeAgent())


@pytest.mark.parametrize(
    "invalid_agent",
    [
        None,
        "rag_agent",
        object(),
    ],
)
def test_invalid_agent_registration_is_rejected(invalid_agent):
    registry = AgentRegistry()

    with pytest.raises(InvalidAgentError):
        registry.register(invalid_agent)


@pytest.mark.parametrize(
    "name",
    [
        "",
        "   ",
        " unknown_agent ",
    ],
)
def test_get_unknown_agent_raises_error(name):
    registry = AgentRegistry()

    with pytest.raises(AgentNotFoundError):
        registry.get(name)


def test_has_agent():
    registry = AgentRegistry()
    registry.register(FakeAgent())

    assert registry.has_agent("test_agent") is True
    assert registry.has_agent("rag_agent") is False


def test_empty_registry_returns_empty_list():
    registry = AgentRegistry()

    assert registry.list_agents() == []
