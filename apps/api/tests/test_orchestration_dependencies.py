from unittest.mock import Mock

from app.core.orchestration_dependencies import (
    get_workflow_orchestrator,
)
from app.orchestration.orchestrator import WorkflowOrchestrator


def test_dependency_returns_workflow_orchestrator():
    registry = Mock()
    db = Mock()

    orchestrator = get_workflow_orchestrator(
        registry=registry,
        db=db,
    )

    assert isinstance(orchestrator, WorkflowOrchestrator)
    assert orchestrator.registry is registry
    assert orchestrator.db is db


def test_each_dependency_call_creates_independent_orchestrators():
    first_registry = Mock()
    second_registry = Mock()

    first_db = Mock()
    second_db = Mock()

    first = get_workflow_orchestrator(
        registry=first_registry,
        db=first_db,
    )
    second = get_workflow_orchestrator(
        registry=second_registry,
        db=second_db,
    )

    assert first is not second

    assert first.registry is first_registry
    assert first.db is first_db

    assert second.registry is second_registry
    assert second.db is second_db
