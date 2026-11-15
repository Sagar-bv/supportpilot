from datetime import datetime, timezone
from types import SimpleNamespace

import pytest

from app.orchestration.execution_context import ExecutionContext
from app.tools.customer_tools import register_customer_tools
from app.tools.knowledge_tools import register_knowledge_tools
from app.tools.registry import ToolRegistry


class FakeDB:
    def __init__(self, result=None):
        self.result = result
        self.statement = None

    def scalar(self, statement):
        self.statement = statement
        return self.result


@pytest.fixture
def context():
    return ExecutionContext.create(
        user_id=10,
        tenant_id=20,
        user_role="agent",
    )


def test_customer_lookup_returns_customer_for_tenant(context):
    customer = SimpleNamespace(
        id=100,
        name="Test Customer",
        email="customer@example.test",
        created_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
    )
    db = FakeDB(customer)
    registry = ToolRegistry()

    register_customer_tools(registry, db)

    result = registry.execute(
        name="lookup_customer",
        agent_name="customer_agent",
        context=context,
        arguments={"customer_id": 100},
    )

    assert result["found"] is True
    assert result["customer"]["id"] == 100
    assert result["customer"]["email"] == "customer@example.test"


def test_customer_lookup_query_is_tenant_scoped(context):
    db = FakeDB(None)
    registry = ToolRegistry()

    register_customer_tools(registry, db)

    registry.execute(
        name="lookup_customer",
        agent_name="customer_agent",
        context=context,
        arguments={"customer_id": 100},
    )

    sql = str(
        db.statement.compile(compile_kwargs={"literal_binds": True})
    )

    assert "customers.tenant_id = 20" in sql
    assert "customers.id = 100" in sql


def test_customer_lookup_returns_not_found_for_other_tenant(context):
    db = FakeDB(None)
    registry = ToolRegistry()

    register_customer_tools(registry, db)

    result = registry.execute(
        name="lookup_customer",
        agent_name="customer_agent",
        context=context,
        arguments={"customer_id": 999},
    )

    assert result == {"found": False, "customer": None}


def test_customer_lookup_rejects_invalid_customer_id(context):
    db = FakeDB()
    registry = ToolRegistry()

    register_customer_tools(registry, db)

    handler = registry.get_tool("lookup_customer").handler

    with pytest.raises(ValueError):
        handler(context, {"customer_id": True})


def test_knowledge_search_uses_authenticated_tenant(
    context,
    monkeypatch,
):
    captured = {}

    def fake_search_with_reranking(
        db,
        query,
        tenant_id,
        top_k,
        candidate_k,
    ):
        captured["tenant_id"] = tenant_id
        captured["query"] = query
        captured["top_k"] = top_k
        captured["candidate_k"] = candidate_k

        return {
            "query": query,
            "retrieval": "dense+full_text+rrf+cross_encoder",
            "results": [
                {
                    "title": "Password Reset",
                    "content": "Follow the password reset instructions.",
                    "citation": {"document_id": 5, "chunk_id": 12},
                    "reranker_score": 0.8,
                    "rrf_score": 0.03,
                }
            ],
        }

    monkeypatch.setattr(
        "app.tools.knowledge_tools.search_with_reranking",
        fake_search_with_reranking,
    )

    registry = ToolRegistry()
    register_knowledge_tools(registry, object())

    result = registry.execute(
        name="search_knowledge_base",
        agent_name="rag_agent",
        context=context,
        arguments={"query": "How do I reset my password?", "top_k": 5},
    )

    assert captured["tenant_id"] == context.tenant_id
    assert captured["query"] == "How do I reset my password?"
    assert captured["top_k"] == 5
    assert captured["candidate_k"] == 20
    assert result["result_count"] == 1
    assert result["results"][0]["title"] == "Password Reset"


def test_knowledge_search_rejects_empty_query(context):
    registry = ToolRegistry()
    register_knowledge_tools(registry, object())

    handler = registry.get_tool("search_knowledge_base").handler

    with pytest.raises(ValueError):
        handler(context, {"query": "   "})


def test_knowledge_search_rejects_invalid_top_k(context):
    registry = ToolRegistry()
    register_knowledge_tools(registry, object())

    handler = registry.get_tool("search_knowledge_base").handler

    with pytest.raises(ValueError):
        handler(context, {"query": "password reset", "top_k": 0})
