from unittest.mock import patch

import pytest

from app.models import AgentExecution, WorkflowExecution
from app.schemas.classification import ClassificationOutput
from uuid import UUID, uuid4


def auth(token):
    return {"Authorization": f"Bearer {token}"}


def knowledge_result():
    return {
        "query": "How do I reset my password?",
        "tenant_id": None,
        "retrieval": "dense+full_text+rrf+cross_encoder",
        "embedding_model": "test-embedding-model",
        "reranker_model": "test-reranker-model",
        "candidate_count": 1,
        "result_count": 1,
        "results": [
            {
                "chunk_id": 901,
                "document_id": 902,
                "document_version": 1,
                "source_id": 903,
                "source_type": "knowledge_article",
                "title": "Password Reset Guide",
                "content": "Open account settings and select Reset Password.",
                "chunk_index": 0,
                "metadata": {},
                "citation": {
                    "title": "Password Reset Guide",
                    "document_id": 902,
                    "version": 1,
                    "chunk_id": 901,
                },
                "rrf_score": 0.03,
                "reranker_score": 1.5,
            }
        ],
    }


def classification(
    *,
    confidence=0.95,
    intent="knowledge_question",
    requires_human=False,
    recommended_agent="rag_agent",
):
    return {
        "classification": ClassificationOutput(
            intent=intent,
            category="technical_support",
            priority="medium",
            confidence=confidence,
            recommended_agent=recommended_agent,
            requires_human=requires_human,
            reasoning_summary="Customer asks a password reset question.",
        ),
        "provider": "test-provider",
        "model": "test-classifier",
        "latency_ms": 5,
    }


def test_workflow_requires_authentication(client):
    response = client.post(
        "/api/v1/workflows/execute",
        json={"message": "How do I reset my password?"},
    )

    assert response.status_code == 401


@pytest.mark.parametrize(
    "message",
    ["", "ab", "x" * 2001],
    ids=["empty", "too-short", "too-long"],
)
def test_workflow_rejects_invalid_messages(client, data, message):
    response = client.post(
        "/api/v1/workflows/execute",
        headers=auth(data["token_a"]),
        json={"message": message},
    )

    assert response.status_code == 422


def test_workflow_executes_real_agent_pipeline(client, data, db_session):
    retrieval = knowledge_result()

    with (
        patch(
            "app.agents.classification_agent.generate_classification",
            return_value=classification(),
        ),
        patch(
            "app.tools.knowledge_tools.search_with_reranking",
            return_value=retrieval,
        ) as mock_search,
        patch(
            "app.agents.rag_agent.generate_answer",
            return_value={
                "answer": "Open account settings and select Reset Password.",
                "provider": "test-provider",
                "model": "test-model",
                "latency_ms": 8,
            },
        ),
    ):
        response = client.post(
            "/api/v1/workflows/execute",
            headers=auth(data["token_a"]),
            json={
                "message": "How do I reset my password?",
                "tenant_id": data["tenant_b"],
            },
        )

    assert response.status_code == 200

    body = response.json()

    assert body["workflow_id"]
    assert body["status"] == "completed"
    assert body["answer"] == (
        "Open account settings and select Reset Password."
    )
    assert "supervisor_agent" in body["completed_agents"]
    assert "rag_agent" in body["completed_agents"]

    assert len(body["citations"]) == 1
    assert body["citations"][0]["title"] == "Password Reset Guide"

    # Tenant identity must come from the authenticated user.
    mock_search.assert_called_once()
    assert mock_search.call_args.kwargs["tenant_id"] == data["tenant_a"]
    assert mock_search.call_args.kwargs["tenant_id"] != data["tenant_b"]

    # Verify workflow execution was persisted in PostgreSQL.
    workflow = (
        db_session.query(WorkflowExecution)
        .filter(
            WorkflowExecution.workflow_id == UUID(body["workflow_id"])
        )
        .one()
    )

    assert workflow.request_id is not None
    assert workflow.tenant_id == data["tenant_a"]
    assert workflow.initiated_by == data["agent_a"]
    assert workflow.status == "completed"
    assert workflow.started_at is not None
    assert workflow.completed_at is not None

    # Verify individual agent executions were persisted.
    agent_executions = (
        db_session.query(AgentExecution)
        .filter(
            AgentExecution.workflow_execution_id == workflow.id
        )
        .order_by(AgentExecution.execution_order)
        .all()
    )

    assert [execution.agent_name for execution in agent_executions] == [
        "supervisor_agent",
        "rag_agent",
    ]

    assert [execution.execution_order for execution in agent_executions] == [
        1,
        2,
    ]

    assert all(
        execution.status == "success"
        for execution in agent_executions
    )

    assert all(
        execution.duration_ms is not None
        and execution.duration_ms >= 0
        for execution in agent_executions
    )

    assert all(
        execution.completed_at is not None
        for execution in agent_executions
    )

    assert all(
        execution.started_at is not None
        for execution in agent_executions
    )

    assert all(
        execution.started_at <= execution.completed_at
        for execution in agent_executions
    )


def test_low_confidence_classification_returns_awaiting_review(
    client,
    data,
    db_session,
):
    with patch(
        "app.agents.classification_agent.generate_classification",
        return_value=classification(confidence=0.40),
    ):
        response = client.post(
            "/api/v1/workflows/execute",
            headers=auth(data["token_a"]),
            json={"message": "I need help with my account."},
        )

    assert response.status_code == 200

    body = response.json()

    assert body["status"] == "awaiting_review"
    assert body["answer"] is None
    assert body["citations"] == []
    # Verify awaiting-review workflow was persisted.
    workflow = (
        db_session.query(WorkflowExecution)
        .filter(
            WorkflowExecution.workflow_id == UUID(body["workflow_id"])
        )
        .one()
    )

    assert workflow.status == "awaiting_review"
    assert workflow.tenant_id == data["tenant_a"]
    assert workflow.initiated_by == data["agent_a"]
    assert workflow.started_at is not None
    assert workflow.completed_at is not None


def test_workflow_classification_failure_returns_failed_status(
    client,
    data,
    db_session,
):
    with patch(
        "app.agents.classification_agent.generate_classification",
        side_effect=RuntimeError("Simulated classification failure"),
    ):
        response = client.post(
            "/api/v1/workflows/execute",
            headers=auth(data["token_a"]),
            json={"message": "How do I reset my password?"},
        )

    assert response.status_code == 200

    body = response.json()

    assert body["status"] == "failed"
    assert body["failure_code"]
    assert body["answer"] is None
    # Verify failed workflow was persisted.
    workflow = (
        db_session.query(WorkflowExecution)
        .filter(
            WorkflowExecution.workflow_id == UUID(body["workflow_id"])
        )
        .one()
    )

    assert workflow.status == "failed"
    assert workflow.tenant_id == data["tenant_a"]
    assert workflow.initiated_by == data["agent_a"]
    assert workflow.failure_code == body["failure_code"]
    assert workflow.started_at is not None
    assert workflow.completed_at is not None


def create_workflow_record(
    db_session,
    *,
    tenant_id,
    initiated_by,
    workflow_status="completed",
):
    workflow = WorkflowExecution(
        workflow_id=uuid4(),
        request_id=uuid4(),
        tenant_id=tenant_id,
        initiated_by=initiated_by,
        status=workflow_status,
        current_agent="rag_agent",
        failure_code=None,
    )

    db_session.add(workflow)
    db_session.flush()

    return workflow


def test_workflow_history_requires_authentication(client):
    response = client.get("/api/v1/workflows")

    assert response.status_code == 401


def test_agent_cannot_access_workflow_history(client, data):
    response = client.get(
        "/api/v1/workflows",
        headers=auth(data["token_b"]),
    )

    assert response.status_code == 403


def test_admin_can_list_own_tenant_workflows(
    client,
    data,
    db_session,
):
    own_workflow = create_workflow_record(
        db_session,
        tenant_id=data["tenant_b"],
        initiated_by=data["admin_b"],
    )

    create_workflow_record(
        db_session,
        tenant_id=data["tenant_a"],
        initiated_by=data["agent_a"],
    )

    db_session.commit()

    response = client.get(
        "/api/v1/workflows",
        headers=auth(data["token_admin_b"]),
    )

    assert response.status_code == 200

    body = response.json()

    returned_ids = {
        item["workflow_id"]
        for item in body["items"]
    }

    assert str(own_workflow.workflow_id) in returned_ids
    assert body["total"] == 1
    assert len(body["items"]) == 1

    assert all(
        item["workflow_id"] != str(own_workflow.workflow_id)
        or item["status"] == "completed"
        for item in body["items"]
    )

    # The response must not expose prompts, answers, or internal metadata.
    assert "answer" not in body["items"][0]
    assert "message" not in body["items"][0]


def test_workflow_history_supports_status_filter(
    client,
    data,
    db_session,
):
    create_workflow_record(
        db_session,
        tenant_id=data["tenant_b"],
        initiated_by=data["admin_b"],
        workflow_status="completed",
    )

    failed_workflow = create_workflow_record(
        db_session,
        tenant_id=data["tenant_b"],
        initiated_by=data["admin_b"],
        workflow_status="failed",
    )

    db_session.commit()

    response = client.get(
        "/api/v1/workflows?status=failed",
        headers=auth(data["token_admin_b"]),
    )

    assert response.status_code == 200

    body = response.json()

    assert body["total"] == 1
    assert len(body["items"]) == 1
    assert body["items"][0]["workflow_id"] == str(
        failed_workflow.workflow_id
    )
    assert body["items"][0]["status"] == "failed"


def test_workflow_history_supports_pagination(
    client,
    data,
    db_session,
):
    for _ in range(3):
        create_workflow_record(
            db_session,
            tenant_id=data["tenant_b"],
            initiated_by=data["admin_b"],
        )

    db_session.commit()

    response = client.get(
        "/api/v1/workflows?limit=2&offset=0",
        headers=auth(data["token_admin_b"]),
    )

    assert response.status_code == 200

    body = response.json()

    assert body["total"] == 3
    assert len(body["items"]) == 2
    assert body["limit"] == 2
    assert body["offset"] == 0


@pytest.mark.parametrize(
    "query",
    [
        "limit=0",
        "limit=101",
        "offset=-1",
        "status=unknown",
    ],
)
def test_workflow_history_rejects_invalid_query_parameters(
    client,
    data,
    query,
):
    response = client.get(
        f"/api/v1/workflows?{query}",
        headers=auth(data["token_admin_b"]),
    )

    assert response.status_code == 422


def test_admin_can_read_workflow_details(
    client,
    data,
    db_session,
):
    workflow = create_workflow_record(
        db_session,
        tenant_id=data["tenant_b"],
        initiated_by=data["admin_b"],
    )

    db_session.add_all([
        AgentExecution(
            workflow_execution_id=workflow.id,
            execution_order=1,
            agent_name="supervisor_agent",
            status="success",
            duration_ms=120,
        ),
        AgentExecution(
            workflow_execution_id=workflow.id,
            execution_order=2,
            agent_name="rag_agent",
            status="success",
            duration_ms=7400,
            metadata_={"internal": "must not be exposed"},
        ),
    ])

    db_session.commit()

    response = client.get(
        f"/api/v1/workflows/{workflow.workflow_id}",
        headers=auth(data["token_admin_b"]),
    )

    assert response.status_code == 200

    body = response.json()

    assert body["workflow_id"] == str(workflow.workflow_id)
    assert body["status"] == "completed"
    assert body["initiated_by"] == data["admin_b"]

    executions = body["agent_executions"]

    assert len(executions) == 2

    assert [
        execution["agent_name"]
        for execution in executions
    ] == [
        "supervisor_agent",
        "rag_agent",
    ]

    assert [
        execution["execution_order"]
        for execution in executions
    ] == [1, 2]

    assert executions[0]["duration_ms"] == 120
    assert executions[1]["duration_ms"] == 7400

    assert "metadata" not in executions[1]
    assert "answer" not in body


def test_workflow_details_require_authentication(client, data, db_session):
    workflow = create_workflow_record(
        db_session,
        tenant_id=data["tenant_b"],
        initiated_by=data["admin_b"],
    )

    db_session.commit()

    response = client.get(
        f"/api/v1/workflows/{workflow.workflow_id}",
    )

    assert response.status_code == 401


def test_agent_cannot_read_workflow_details(
    client,
    data,
    db_session,
):
    workflow = create_workflow_record(
        db_session,
        tenant_id=data["tenant_b"],
        initiated_by=data["admin_b"],
    )

    db_session.commit()

    response = client.get(
        f"/api/v1/workflows/{workflow.workflow_id}",
        headers=auth(data["token_b"]),
    )

    assert response.status_code == 403


def test_tenant_cannot_read_another_tenants_workflow_details(
    client,
    data,
    db_session,
):
    workflow = create_workflow_record(
        db_session,
        tenant_id=data["tenant_a"],
        initiated_by=data["agent_a"],
    )

    db_session.commit()

    response = client.get(
        f"/api/v1/workflows/{workflow.workflow_id}",
        headers=auth(data["token_admin_b"]),
    )

    assert response.status_code == 404


def test_workflow_details_return_404_for_unknown_workflow(
    client,
    data,
):
    response = client.get(
        f"/api/v1/workflows/{uuid4()}",
        headers=auth(data["token_admin_b"]),
    )

    assert response.status_code == 404


def test_workflow_details_reject_invalid_uuid(client, data):
    response = client.get(
        "/api/v1/workflows/not-a-valid-uuid",
        headers=auth(data["token_admin_b"]),
    )

    assert response.status_code == 422


def test_admin_can_list_agent_executions(
    client,
    data,
    db_session,
):
    workflow = create_workflow_record(
        db_session,
        tenant_id=data["tenant_b"],
        initiated_by=data["admin_b"],
    )

    db_session.add_all([
        AgentExecution(
            workflow_execution_id=workflow.id,
            execution_order=1,
            agent_name="supervisor_agent",
            status="success",
            duration_ms=120,
        ),
        AgentExecution(
            workflow_execution_id=workflow.id,
            execution_order=2,
            agent_name="rag_agent",
            status="success",
            duration_ms=7400,
        ),
    ])

    db_session.commit()

    response = client.get(
        f"/api/v1/workflows/{workflow.workflow_id}/executions",
        headers=auth(data["token_admin_b"]),
    )

    assert response.status_code == 200

    body = response.json()

    assert body["workflow_id"] == str(workflow.workflow_id)
    assert body["total"] == 2
    assert len(body["items"]) == 2

    assert [
        item["agent_name"]
        for item in body["items"]
    ] == [
        "supervisor_agent",
        "rag_agent",
    ]

    assert [
        item["execution_order"]
        for item in body["items"]
    ] == [1, 2]

    assert body["items"][0]["duration_ms"] == 120
    assert body["items"][1]["duration_ms"] == 7400

    assert "metadata" not in body["items"][0]


def test_agent_execution_history_requires_authentication(
    client,
    data,
    db_session,
):
    workflow = create_workflow_record(
        db_session,
        tenant_id=data["tenant_b"],
        initiated_by=data["admin_b"],
    )

    db_session.commit()

    response = client.get(
        f"/api/v1/workflows/{workflow.workflow_id}/executions",
    )

    assert response.status_code == 401


def test_agent_cannot_list_agent_executions(
    client,
    data,
    db_session,
):
    workflow = create_workflow_record(
        db_session,
        tenant_id=data["tenant_b"],
        initiated_by=data["admin_b"],
    )

    db_session.commit()

    response = client.get(
        f"/api/v1/workflows/{workflow.workflow_id}/executions",
        headers=auth(data["token_b"]),
    )

    assert response.status_code == 403


def test_tenant_cannot_list_another_tenants_agent_executions(
    client,
    data,
    db_session,
):
    workflow = create_workflow_record(
        db_session,
        tenant_id=data["tenant_a"],
        initiated_by=data["agent_a"],
    )

    db_session.commit()

    response = client.get(
        f"/api/v1/workflows/{workflow.workflow_id}/executions",
        headers=auth(data["token_admin_b"]),
    )

    assert response.status_code == 404


def test_agent_execution_history_returns_404_for_unknown_workflow(
    client,
    data,
):
    response = client.get(
        f"/api/v1/workflows/{uuid4()}/executions",
        headers=auth(data["token_admin_b"]),
    )

    assert response.status_code == 404


def test_agent_execution_history_returns_empty_list(
    client,
    data,
    db_session,
):
    workflow = create_workflow_record(
        db_session,
        tenant_id=data["tenant_b"],
        initiated_by=data["admin_b"],
    )

    db_session.commit()

    response = client.get(
        f"/api/v1/workflows/{workflow.workflow_id}/executions",
        headers=auth(data["token_admin_b"]),
    )

    assert response.status_code == 200

    body = response.json()

    assert body["workflow_id"] == str(workflow.workflow_id)
    assert body["items"] == []
    assert body["total"] == 0


def test_agent_execution_history_rejects_invalid_uuid(
    client,
    data,
):
    response = client.get(
        "/api/v1/workflows/not-a-valid-uuid/executions",
        headers=auth(data["token_admin_b"]),
    )

    assert response.status_code == 422


def customer_classification():
    return classification(
        intent="customer_information",
        recommended_agent="customer_agent",
    )


@pytest.mark.parametrize(
    ("request_field", "fixture_key"),
    [
        ("customer_id", "customer_a"),
        ("ticket_id", "ticket_a"),
    ],
    ids=["lookup-by-customer-id", "lookup-by-ticket-id"],
)
def test_customer_workflow_returns_customer_information(
    client,
    data,
    request_field,
    fixture_key,
):
    payload = {
        "message": "Show me the customer information.",
        request_field: data[fixture_key],
    }

    with patch(
        "app.agents.classification_agent.generate_classification",
        return_value=customer_classification(),
    ):
        response = client.post(
            "/api/v1/workflows/execute",
            headers=auth(data["token_a"]),
            json=payload,
        )

    assert response.status_code == 200

    body = response.json()

    assert body["status"] == "completed"
    assert body["answer"] is not None
    assert "Test Customer A" in body["answer"]
    assert "customer-a-" in body["answer"]
    assert "supervisor_agent" in body["completed_agents"]
    assert "customer_agent" in body["completed_agents"]
    assert "rag_agent" not in body["completed_agents"]


def test_customer_workflow_requires_lookup_identifier(
    client,
    data,
    db_session,
):
    with patch(
        "app.agents.classification_agent.generate_classification",
        return_value=customer_classification(),
    ):
        response = client.post(
            "/api/v1/workflows/execute",
            headers=auth(data["token_a"]),
            json={
                "message": "Show me the customer information.",
            },
        )

    assert response.status_code == 200

    body = response.json()

    assert body["status"] == "awaiting_review"
    assert body["answer"] is None
    assert body["citations"] == []

    workflow = (
        db_session.query(WorkflowExecution)
        .filter(
            WorkflowExecution.workflow_id == UUID(body["workflow_id"])
        )
        .one()
    )

    assert workflow.status == "awaiting_review"

    executions = (
        db_session.query(AgentExecution)
        .filter(
            AgentExecution.workflow_execution_id == workflow.id
        )
        .order_by(AgentExecution.execution_order)
        .all()
    )

    assert [
        execution.agent_name
        for execution in executions
    ] == [
        "supervisor_agent",
        "customer_agent",
    ]

    assert executions[-1].status == "needs_review"


@pytest.mark.parametrize(
    ("request_field", "fixture_key"),
    [
        ("customer_id", "customer_b"),
        ("ticket_id", "ticket_b"),
    ],
    ids=["cross-tenant-customer", "cross-tenant-ticket"],
)
def test_customer_workflow_cannot_access_another_tenants_data(
    client,
    data,
    request_field,
    fixture_key,
):
    payload = {
        "message": "Show me the customer information.",
        request_field: data[fixture_key],
    }

    with patch(
        "app.agents.classification_agent.generate_classification",
        return_value=customer_classification(),
    ):
        response = client.post(
            "/api/v1/workflows/execute",
            headers=auth(data["token_a"]),
            json=payload,
        )

    assert response.status_code == 200

    body = response.json()

    assert body["status"] == "completed"
    assert body["answer"] is not None
    assert "Test Customer B" not in body["answer"]
    assert "customer-b-" not in body["answer"]


def test_workflow_rejects_both_customer_and_ticket_identifiers(
    client,
    data,
):
    response = client.post(
        "/api/v1/workflows/execute",
        headers=auth(data["token_a"]),
        json={
            "message": "Show me the customer information.",
            "customer_id": data["customer_a"],
            "ticket_id": data["ticket_a"],
        },
    )

    assert response.status_code == 422
