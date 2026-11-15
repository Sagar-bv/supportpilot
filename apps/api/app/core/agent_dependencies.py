from typing import Annotated

from fastapi import Depends
from sqlalchemy.orm import Session

from app.agents.classification_agent import ClassificationAgent
from app.agents.rag_agent import RagAgent
from app.agents.registry import AgentRegistry
from app.db.dependencies import get_db
from app.tools.customer_tools import register_customer_tools
from app.tools.knowledge_tools import register_knowledge_tools
from app.tools.registry import ToolRegistry
from app.tools.ticket_tools import register_ticket_tools
from app.agents.supervisor_agent import SupervisorAgent
from app.agents.customer_agent import CustomerAgent


def get_agent_registry(
    db: Annotated[Session, Depends(get_db)],
) -> AgentRegistry:
    """
    Build agent and tool registries for the current API request.

    Tool handlers capture the current request's database session.
    Never cache this registry globally or reuse it across requests.
    """

    tool_registry = ToolRegistry()

    register_knowledge_tools(tool_registry, db)
    register_customer_tools(tool_registry, db)
    register_ticket_tools(tool_registry, db)

    agent_registry = AgentRegistry()

    agent_registry.register(ClassificationAgent())
    agent_registry.register(RagAgent(tool_registry))
    agent_registry.register(CustomerAgent(tool_registry))
    agent_registry.register(SupervisorAgent(agent_registry))

    return agent_registry
