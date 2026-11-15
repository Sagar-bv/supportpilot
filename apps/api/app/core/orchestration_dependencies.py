from typing import Annotated

from fastapi import Depends
from sqlalchemy.orm import Session

from app.agents.registry import AgentRegistry
from app.core.agent_dependencies import get_agent_registry
from app.db.dependencies import get_db
from app.orchestration.orchestrator import WorkflowOrchestrator


def get_workflow_orchestrator(
    registry: Annotated[
        AgentRegistry,
        Depends(get_agent_registry),
    ],
    db: Annotated[
        Session,
        Depends(get_db),
    ],
) -> WorkflowOrchestrator:
    """
    Build a request-scoped orchestrator using the same
    database session as the agent and tool registries.
    """
    return WorkflowOrchestrator(
        registry=registry,
        db=db,
    )
