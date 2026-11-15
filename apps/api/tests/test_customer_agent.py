import pytest

from app.agents.base import AgentStatus
from app.agents.customer_agent import CustomerAgent
from app.orchestration.execution_context import ExecutionContext
from app.tools.registry import ToolAuthorizationError


class FakeRegistry:
    def __init__(self, result=None, error=None):
        self.result = result
        self.error = error
        self.calls = []

    def execute(self, **kwargs):
        self.calls.append(kwargs)

        if self.error:
            raise self.error

        return self.result


def make_context(customer_id=None, ticket_id=None):
    return ExecutionContext.create(
        user_id=10,
        tenant_id=20,
        user_role="agent",
        customer_id=customer_id,
        ticket_id=ticket_id,
    )


def test_customer_agent_looks_up_customer_by_customer_id():
    registry = FakeRegistry(
        result={
            "found": True,
            "customer": {
                "id": 100,
                "name": "Test Customer",
                "email": "customer@example.test",
            },
        }
    )

    agent = CustomerAgent(registry)

    result = agent.run(
        context=make_context(customer_id=100),
        task={"query": "Show customer information"},
    )

    assert result.status == AgentStatus.SUCCESS
    assert result.output["found"] is True
    assert result.output["customer"]["id"] == 100
    assert result.output["customer"]["name"] == "Test Customer"

    assert registry.calls[0]["name"] == "lookup_customer"
    assert registry.calls[0]["arguments"] == {"customer_id": 100}


def test_customer_agent_looks_up_customer_using_ticket_id():
    registry = FakeRegistry(
        result={
            "found": True,
            "ticket": {
                "id": 500,
                "customer": {
                    "id": 100,
                    "name": "Test Customer",
                    "email": "customer@example.test",
                },
            },
        }
    )

    agent = CustomerAgent(registry)

    result = agent.run(
        context=make_context(ticket_id=500),
        task={"query": "Who is the customer for this ticket?"},
    )

    assert result.status == AgentStatus.SUCCESS
    assert result.output["customer"]["id"] == 100

    assert registry.calls[0]["name"] == "lookup_ticket"
    assert registry.calls[0]["arguments"] == {"ticket_id": 500}


def test_customer_agent_requires_customer_or_ticket_id():
    registry = FakeRegistry()
    agent = CustomerAgent(registry)

    result = agent.run(
        context=make_context(),
        task={"query": "Show customer information"},
    )

    assert result.status == AgentStatus.NEEDS_REVIEW
    assert result.error_code == "customer_identifier_required"
    assert registry.calls == []


def test_customer_agent_returns_not_found_for_unknown_customer():
    registry = FakeRegistry(
        result={
            "found": False,
            "customer": None,
        }
    )

    agent = CustomerAgent(registry)

    result = agent.run(
        context=make_context(customer_id=999),
        task={"query": "Show customer information"},
    )

    assert result.status == AgentStatus.SUCCESS
    assert result.output["found"] is False
    assert result.output["customer"] is None


def test_customer_agent_rejects_unsupported_task_fields():
    registry = FakeRegistry()
    agent = CustomerAgent(registry)

    result = agent.run(
        context=make_context(customer_id=100),
        task={
            "query": "Show customer information",
            "tenant_id": 999,
        },
    )

    assert result.status == AgentStatus.FAILURE
    assert result.error_code == "unsupported_task_field"
    assert registry.calls == []


def test_customer_agent_handles_tool_authorization_failure():
    registry = FakeRegistry(
        error=ToolAuthorizationError("Not authorized")
    )

    agent = CustomerAgent(registry)

    result = agent.run(
        context=make_context(customer_id=100),
        task={"query": "Show customer information"},
    )

    assert result.status == AgentStatus.FAILURE
    assert result.error_code == "tool_not_authorized"
