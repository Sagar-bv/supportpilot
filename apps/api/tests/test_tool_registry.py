import pytest

from app.orchestration.execution_context import ExecutionContext
from app.tools.registry import (
    ToolAuthorizationError,
    ToolDefinition,
    ToolNotFoundError,
    ToolPermission,
    ToolRegistry,
)


@pytest.fixture
def context():
    return ExecutionContext.create(
        user_id=10,
        tenant_id=20,
        user_role="agent",
    )


@pytest.fixture
def registry():
    tool_registry = ToolRegistry()

    tool_registry.register(
        ToolDefinition(
            name="lookup_customer",
            description="Look up a customer within the authenticated tenant",
            permission=ToolPermission.READ_CUSTOMER,
            allowed_agents=frozenset({"customer_agent"}),
            handler=lambda context, arguments: {
                "tenant_id": context.tenant_id,
                "customer_id": arguments["customer_id"],
            },
        )
    )

    return tool_registry


def test_registered_tool_executes_for_authorized_agent(registry, context):
    result = registry.execute(
        name="lookup_customer",
        agent_name="customer_agent",
        context=context,
        arguments={"customer_id": 100},
    )

    assert result == {
        "tenant_id": 20,
        "customer_id": 100,
    }


def test_unregistered_tool_is_rejected(registry, context):
    with pytest.raises(ToolNotFoundError):
        registry.execute(
            name="delete_everything",
            agent_name="customer_agent",
            context=context,
            arguments={},
        )


def test_agent_cannot_execute_another_agents_tool(registry, context):
    with pytest.raises(ToolAuthorizationError):
        registry.execute(
            name="lookup_customer",
            agent_name="rag_agent",
            context=context,
            arguments={"customer_id": 100},
        )


def test_user_role_without_permission_is_rejected(registry):
    restricted_context = ExecutionContext.create(
        user_id=11,
        tenant_id=20,
        user_role="viewer",
    )

    with pytest.raises(ToolAuthorizationError):
        registry.execute(
            name="lookup_customer",
            agent_name="customer_agent",
            context=restricted_context,
            arguments={"customer_id": 100},
        )


def test_agent_tool_listing_respects_permissions(registry, context):
    tools = registry.list_tools_for_agent(
        agent_name="customer_agent",
        context=context,
    )

    assert [tool["name"] for tool in tools] == ["lookup_customer"]

    unavailable = registry.list_tools_for_agent(
        agent_name="rag_agent",
        context=context,
    )

    assert unavailable == []


def test_each_execution_context_gets_unique_request_id():
    first = ExecutionContext.create(1, 10, "agent")
    second = ExecutionContext.create(1, 10, "agent")

    assert first.request_id != second.request_id


def test_duplicate_tool_registration_is_rejected(registry):
    with pytest.raises(ValueError):
        registry.register(
            ToolDefinition(
                name="lookup_customer",
                description="Duplicate tool",
                permission=ToolPermission.READ_CUSTOMER,
                allowed_agents=frozenset({"customer_agent"}),
                handler=lambda context, arguments: {},
            )
        )
