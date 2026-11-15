from app.models.ticket_event import TicketEvent
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest

from app.orchestration.execution_context import ExecutionContext
from app.tools.registry import ToolRegistry
from app.tools.ticket_tools import register_ticket_tools
from app.tools.registry import ToolAuthorizationError


class FakeDB:
    def __init__(self, scalar_results=None, execute_result=None, messages=None):
        self.scalar_results = list(scalar_results or [])
        self.execute_result = execute_result
        self.messages = messages or []
        self.statements = []
        self.added = []
        self.committed = False
        self.rolled_back = False

    def scalar(self, statement):
        self.statements.append(statement)
        return self.scalar_results.pop(0) if self.scalar_results else None

    def execute(self, statement):
        self.statements.append(statement)
        return self.execute_result

    def scalars(self, statement):
        self.statements.append(statement)
        return SimpleNamespace(all=lambda: self.messages)

    def add(self, instance):
        self.added.append(instance)

    def commit(self):
        self.committed = True

    def refresh(self, instance):
        pass

    def rollback(self):
        self.rolled_back = True


@pytest.fixture
def context():
    return ExecutionContext.create(
        user_id=10,
        tenant_id=20,
        user_role="agent",
    )


def make_ticket_row():
    customer = SimpleNamespace(
        id=100,
        tenant_id=20,
        name="Test Customer",
        email="customer@example.test",
    )
    assignee = SimpleNamespace(
        id=10,
        tenant_id=20,
        full_name="Test Agent",
    )
    ticket = SimpleNamespace(
        id=500,
        subject="Login problem",
        description="Unable to log in",
        status="open",
        priority="high",
        created_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
        updated_at=datetime(2026, 1, 2, tzinfo=timezone.utc),
    )
    return ticket, customer, assignee


def test_ticket_lookup_returns_ticket_details(context):
    row = make_ticket_row()
    db = FakeDB(execute_result=SimpleNamespace(first=lambda: row))
    registry = ToolRegistry()

    register_ticket_tools(registry, db)

    result = registry.execute(
        name="lookup_ticket",
        agent_name="resolution_agent",
        context=context,
        arguments={"ticket_id": 500},
    )

    assert result["found"] is True
    assert result["ticket"]["id"] == 500
    assert result["ticket"]["customer"]["name"] == "Test Customer"
    assert result["ticket"]["assignee"]["name"] == "Test Agent"


def test_ticket_lookup_query_is_tenant_scoped(context):
    db = FakeDB(execute_result=SimpleNamespace(first=lambda: None))
    registry = ToolRegistry()

    register_ticket_tools(registry, db)

    registry.execute(
        name="lookup_ticket",
        agent_name="resolution_agent",
        context=context,
        arguments={"ticket_id": 500},
    )

    sql = str(
        db.statements[0].compile(compile_kwargs={"literal_binds": True})
    )

    assert "tickets.tenant_id = 20" in sql
    assert "tickets.id = 500" in sql
    assert "customers.tenant_id = 20" in sql


def test_ticket_lookup_returns_not_found(context):
    db = FakeDB(execute_result=SimpleNamespace(first=lambda: None))
    registry = ToolRegistry()

    register_ticket_tools(registry, db)

    result = registry.execute(
        name="lookup_ticket",
        agent_name="resolution_agent",
        context=context,
        arguments={"ticket_id": 999},
    )

    assert result == {"found": False, "ticket": None}


def test_ticket_lookup_rejects_boolean_id(context):
    db = FakeDB()
    registry = ToolRegistry()

    register_ticket_tools(registry, db)

    handler = registry.get_tool("lookup_ticket").handler

    with pytest.raises(ValueError):
        handler(context, {"ticket_id": True})


def test_ticket_messages_are_returned_in_order(context):
    messages = [
        SimpleNamespace(
            id=1,
            sender_type="customer",
            sender_id=100,
            body="I cannot log in",
            created_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
        ),
        SimpleNamespace(
            id=2,
            sender_type="agent",
            sender_id=10,
            body="We are investigating",
            created_at=datetime(2026, 1, 2, tzinfo=timezone.utc),
        ),
    ]

    db = FakeDB(scalar_results=[SimpleNamespace(id=500)], messages=messages)
    registry = ToolRegistry()

    register_ticket_tools(registry, db)

    result = registry.execute(
        name="get_ticket_messages",
        agent_name="resolution_agent",
        context=context,
        arguments={"ticket_id": 500},
    )

    assert result["found"] is True
    assert len(result["messages"]) == 2
    assert result["messages"][0]["body"] == "I cannot log in"
    assert result["messages"][1]["body"] == "We are investigating"


def test_ticket_messages_return_not_found_for_other_tenant(context):
    db = FakeDB(scalar_results=[None])
    registry = ToolRegistry()

    register_ticket_tools(registry, db)

    result = registry.execute(
        name="get_ticket_messages",
        agent_name="resolution_agent",
        context=context,
        arguments={"ticket_id": 999},
    )

    assert result == {
        "found": False,
        "messages": [],
    }


def test_ticket_tools_reject_invalid_arguments(context):
    db = FakeDB()
    registry = ToolRegistry()

    register_ticket_tools(registry, db)

    handler = registry.get_tool("get_ticket_messages").handler

    with pytest.raises(ValueError):
        handler(context, {"ticket_id": -1})


def make_mutable_ticket():
    return SimpleNamespace(
        id=500,
        tenant_id=20,
        status="open",
        priority="medium",
        assignee_id=None,
        updated_at=datetime(2026, 1, 2, tzinfo=timezone.utc),
    )


def test_update_ticket_changes_status_and_creates_audit_event(context):
    ticket = make_mutable_ticket()
    db = FakeDB(scalar_results=[ticket])
    registry = ToolRegistry()
    register_ticket_tools(registry, db)

    result = registry.execute(
        name="update_ticket",
        agent_name="resolution_agent",
        context=context,
        arguments={
            "ticket_id": 500,
            "status": "in_progress",
        },
    )

    assert result["updated"] is True
    assert ticket.status == "in_progress"
    assert db.committed is True
    assert db.rolled_back is False

    events = [item for item in db.added if isinstance(item, TicketEvent)]

    assert len(events) == 1
    assert events[0].actor_id == context.user_id
    assert events[0].event_type == "ticket_status_changed"
    assert '"before": "open"' in events[0].details
    assert '"after": "in_progress"' in events[0].details


def test_update_ticket_changes_multiple_fields(context):
    ticket = make_mutable_ticket()
    db = FakeDB(scalar_results=[ticket])
    registry = ToolRegistry()
    register_ticket_tools(registry, db)

    result = registry.execute(
        name="update_ticket",
        agent_name="resolution_agent",
        context=context,
        arguments={
            "ticket_id": 500,
            "status": "pending",
            "priority": "urgent",
        },
    )

    assert result["updated"] is True
    assert ticket.status == "pending"
    assert ticket.priority == "urgent"

    events = [item for item in db.added if isinstance(item, TicketEvent)]

    assert len(events) == 2
    assert {event.event_type for event in events} == {
        "ticket_status_changed",
        "ticket_priority_changed",
    }


def test_update_ticket_assigns_active_same_tenant_user(context):
    ticket = make_mutable_ticket()
    assignee = SimpleNamespace(id=15, tenant_id=20, is_active=True)

    db = FakeDB(scalar_results=[ticket, assignee])
    registry = ToolRegistry()
    register_ticket_tools(registry, db)

    result = registry.execute(
        name="update_ticket",
        agent_name="resolution_agent",
        context=context,
        arguments={
            "ticket_id": 500,
            "assignee_id": 15,
        },
    )

    assert result["updated"] is True
    assert ticket.assignee_id == 15

    events = [item for item in db.added if isinstance(item, TicketEvent)]
    assert len(events) == 1
    assert events[0].event_type == "ticket_assignee_changed"


def test_update_ticket_rejects_assignee_not_found(context):
    ticket = make_mutable_ticket()
    db = FakeDB(scalar_results=[ticket, None])
    registry = ToolRegistry()
    register_ticket_tools(registry, db)

    result = registry.execute(
        name="update_ticket",
        agent_name="resolution_agent",
        context=context,
        arguments={
            "ticket_id": 500,
            "assignee_id": 999,
        },
    )

    assert result["updated"] is False
    assert ticket.assignee_id is None
    assert db.committed is False
    assert db.added == []


def test_update_ticket_returns_not_found_for_other_tenant(context):
    db = FakeDB(scalar_results=[None])
    registry = ToolRegistry()
    register_ticket_tools(registry, db)

    result = registry.execute(
        name="update_ticket",
        agent_name="resolution_agent",
        context=context,
        arguments={
            "ticket_id": 999,
            "status": "resolved",
        },
    )

    assert result["found"] is False
    assert result["updated"] is False
    assert db.committed is False


def test_update_ticket_rejects_invalid_status(context):
    db = FakeDB()
    registry = ToolRegistry()
    register_ticket_tools(registry, db)

    handler = registry.get_tool("update_ticket").handler

    with pytest.raises(ValueError):
        handler(
            context,
            {"ticket_id": 500, "status": "invalid_status"},
        )

    assert db.statements == []


def test_update_ticket_does_not_create_event_for_unchanged_value(context):
    ticket = make_mutable_ticket()
    db = FakeDB(scalar_results=[ticket])
    registry = ToolRegistry()
    register_ticket_tools(registry, db)

    result = registry.execute(
        name="update_ticket",
        agent_name="resolution_agent",
        context=context,
        arguments={
            "ticket_id": 500,
            "status": "open",
        },
    )

    assert result["updated"] is False
    assert db.committed is False
    assert db.added == []


def test_update_ticket_rejects_customer_agent(context):
    db = FakeDB()
    registry = ToolRegistry()
    register_ticket_tools(registry, db)

    with pytest.raises(ToolAuthorizationError):
        registry.execute(
            name="update_ticket",
            agent_name="customer_agent",
            context=context,
            arguments={
                "ticket_id": 500,
                "status": "resolved",
            },
        )

    assert db.statements == []


def test_get_ticket_messages_rejects_customer_agent(context):
    db = FakeDB()
    registry = ToolRegistry()
    register_ticket_tools(registry, db)

    with pytest.raises(ToolAuthorizationError):
        registry.execute(
            name="get_ticket_messages",
            agent_name="customer_agent",
            context=context,
            arguments={"ticket_id": 500},
        )

    assert db.statements == []


def test_ticket_messages_ownership_query_is_tenant_scoped(context):
    db = FakeDB(scalar_results=[None])
    registry = ToolRegistry()
    register_ticket_tools(registry, db)

    registry.execute(
        name="get_ticket_messages",
        agent_name="resolution_agent",
        context=context,
        arguments={"ticket_id": 999},
    )

    sql = str(
        db.statements[0].compile(
            compile_kwargs={"literal_binds": True}
        )
    )

    assert "tickets.tenant_id = 20" in sql
    assert "tickets.id = 999" in sql


def test_update_ticket_query_is_tenant_scoped(context):
    db = FakeDB(scalar_results=[None])
    registry = ToolRegistry()
    register_ticket_tools(registry, db)

    registry.execute(
        name="update_ticket",
        agent_name="resolution_agent",
        context=context,
        arguments={
            "ticket_id": 999,
            "status": "resolved",
        },
    )

    sql = str(
        db.statements[0].compile(
            compile_kwargs={"literal_binds": True}
        )
    )

    assert "tickets.tenant_id = 20" in sql
    assert "tickets.id = 999" in sql
