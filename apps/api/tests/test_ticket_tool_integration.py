
import json

import pytest
from sqlalchemy import create_engine, event, select
from sqlalchemy.orm import sessionmaker

from app.models.ticket import Ticket
from app.models.ticket_event import TicketEvent
from app.orchestration.execution_context import ExecutionContext
from app.tools.registry import ToolExecutionError, ToolRegistry
from app.tools.ticket_tools import register_ticket_tools


def make_registry(db, user_id, tenant_id):
    context = ExecutionContext.create(
        user_id=user_id,
        tenant_id=tenant_id,
        user_role="agent",
    )

    registry = ToolRegistry()
    register_ticket_tools(registry, db)

    return registry, context


def test_update_ticket_persists_ticket_and_audit_event(
    test_database_url,
    data,
):
    engine = create_engine(test_database_url, pool_pre_ping=True)
    TestSession = sessionmaker(bind=engine, autoflush=False)

    try:
        with TestSession() as db:
            registry, context = make_registry(
                db,
                data["agent_a"],
                data["tenant_a"],
            )

            result = registry.execute(
                name="update_ticket",
                agent_name="resolution_agent",
                context=context,
                arguments={
                    "ticket_id": data["ticket_a"],
                    "status": "in_progress",
                    "priority": "high",
                },
            )

            assert result["updated"] is True

        # Verify persistence using a fresh database session.
        with TestSession() as verification_db:
            ticket = verification_db.get(Ticket, data["ticket_a"])

            assert ticket.status == "in_progress"
            assert ticket.priority == "high"

            events = verification_db.scalars(
                select(TicketEvent).where(
                    TicketEvent.ticket_id == data["ticket_a"]
                )
            ).all()

            assert len(events) == 2
            assert {item.event_type for item in events} == {
                "ticket_status_changed",
                "ticket_priority_changed",
            }

            assert all(
                item.actor_id == data["agent_a"]
                for item in events
            )

            status_event = next(
                item for item in events
                if item.event_type == "ticket_status_changed"
            )

            details = json.loads(status_event.details)

            assert details == {
                "before": "open",
                "after": "in_progress",
            }

    finally:
        engine.dispose()


def test_agent_cannot_update_another_tenants_ticket(
    test_database_url,
    data,
):
    engine = create_engine(test_database_url, pool_pre_ping=True)
    TestSession = sessionmaker(bind=engine, autoflush=False)

    try:
        with TestSession() as db:
            registry, context = make_registry(
                db,
                data["agent_b"],
                data["tenant_b"],
            )

            result = registry.execute(
                name="update_ticket",
                agent_name="resolution_agent",
                context=context,
                arguments={
                    "ticket_id": data["ticket_a"],
                    "status": "resolved",
                },
            )

            assert result["found"] is False
            assert result["updated"] is False

        with TestSession() as verification_db:
            ticket = verification_db.get(Ticket, data["ticket_a"])

            assert ticket.status == "open"

            events = verification_db.scalars(
                select(TicketEvent).where(
                    TicketEvent.ticket_id == data["ticket_a"]
                )
            ).all()

            assert events == []

    finally:
        engine.dispose()


def test_ticket_update_rolls_back_when_audit_insert_fails(
    test_database_url,
    data,
):
    engine = create_engine(test_database_url, pool_pre_ping=True)
    TestSession = sessionmaker(bind=engine, autoflush=False)

    def fail_on_audit_insert(
        connection,
        cursor,
        statement,
        parameters,
        execution_context,
        executemany,
    ):
        if "insert into ticket_events" in statement.lower():
            raise RuntimeError("Simulated audit insert failure")

    try:
        with TestSession() as db:
            registry, context = make_registry(
                db,
                data["agent_a"],
                data["tenant_a"],
            )

            event.listen(
                engine,
                "before_cursor_execute",
                fail_on_audit_insert,
            )

            try:
                with pytest.raises(ToolExecutionError):
                    registry.execute(
                        name="update_ticket",
                        agent_name="resolution_agent",
                        context=context,
                        arguments={
                            "ticket_id": data["ticket_a"],
                            "status": "resolved",
                        },
                    )
            finally:
                event.remove(
                    engine,
                    "before_cursor_execute",
                    fail_on_audit_insert,
                )

        # Verify rollback using a fresh session.
        with TestSession() as verification_db:
            ticket = verification_db.get(Ticket, data["ticket_a"])

            assert ticket.status == "open"

            events = verification_db.scalars(
                select(TicketEvent).where(
                    TicketEvent.ticket_id == data["ticket_a"]
                )
            ).all()

            assert events == []

    finally:
        engine.dispose()
