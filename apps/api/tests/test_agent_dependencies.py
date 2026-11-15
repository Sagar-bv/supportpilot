from unittest.mock import Mock

from app.agents.classification_agent import ClassificationAgent
from app.agents.rag_agent import RagAgent
from app.core.agent_dependencies import get_agent_registry
from app.tools.registry import ToolRegistry
from app.agents.supervisor_agent import SupervisorAgent
from app.agents.customer_agent import CustomerAgent


def test_agent_registry_contains_expected_agents():
    db = Mock()

    registry = get_agent_registry(db)

    assert registry.list_agents() == [
        "classification_agent",
        "rag_agent",
        "customer_agent",
        "supervisor_agent",
    ]


def test_supervisor_agent_receives_shared_agent_registry():
    db = Mock()

    registry = get_agent_registry(db)

    supervisor_agent = registry.get("supervisor_agent")

    assert isinstance(supervisor_agent, SupervisorAgent)
    assert supervisor_agent.registry is registry


def test_supervisor_can_access_classification_agent():
    db = Mock()

    registry = get_agent_registry(db)

    supervisor_agent = registry.get("supervisor_agent")

    classification_agent = supervisor_agent.registry.get(
        "classification_agent"
    )

    assert isinstance(classification_agent, ClassificationAgent)


def test_classification_agent_is_independent_of_tool_registry():
    db = Mock()

    registry = get_agent_registry(db)

    classification_agent = registry.get("classification_agent")

    assert isinstance(classification_agent, ClassificationAgent)
    assert not hasattr(classification_agent, "registry")


def test_rag_agent_receives_registered_tool_registry():
    db = Mock()

    registry = get_agent_registry(db)

    rag_agent = registry.get("rag_agent")

    assert isinstance(rag_agent, RagAgent)
    assert isinstance(rag_agent.registry, ToolRegistry)

    assert rag_agent.registry.get_tool(
        "search_knowledge_base"
    ).name == "search_knowledge_base"


def test_all_existing_tool_groups_are_registered():
    db = Mock()

    registry = get_agent_registry(db)
    tool_registry = registry.get("rag_agent").registry

    expected_tools = {
        "search_knowledge_base",
        "lookup_customer",
        "lookup_ticket",
        "get_ticket_messages",
        "update_ticket",
    }

    actual_tools = {
        name
        for name in expected_tools
        if tool_registry.get_tool(name).name == name
    }

    assert actual_tools == expected_tools


def test_each_dependency_call_creates_independent_registries():
    first_db = Mock()
    second_db = Mock()

    first = get_agent_registry(first_db)
    second = get_agent_registry(second_db)

    assert first is not second
    assert first.get("rag_agent").registry is not (
        second.get("rag_agent").registry
    )

    assert first.get("rag_agent").registry.get_tool(
        "search_knowledge_base"
    ).handler != second.get("rag_agent").registry.get_tool(
        "search_knowledge_base"
    ).handler


def test_customer_agent_receives_registered_tool_registry():
    db = Mock()

    registry = get_agent_registry(db)

    customer_agent = registry.get("customer_agent")

    assert isinstance(customer_agent, CustomerAgent)
    assert isinstance(customer_agent.registry, ToolRegistry)

    assert customer_agent.registry.get_tool(
        "lookup_customer"
    ).name == "lookup_customer"
