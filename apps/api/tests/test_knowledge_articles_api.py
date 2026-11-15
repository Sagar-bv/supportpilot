from sqlalchemy import select, func

from app.models.knowledge_article import KnowledgeArticle
from app.models.rag import (
    RagChunk,
    RagDocument,
    RagIngestionJob,
    RagSource,
)

from tests.conftest import auth
from app.services import rag_ingestion


def test_admin_can_delete_own_knowledge_article(client, data):
    response = client.delete(
        f"/api/v1/knowledge-base/{data['article_b']}",
        headers=auth(data["token_admin_b"]),
    )

    assert response.status_code == 204


def test_agent_cannot_delete_knowledge_article(client, data):
    response = client.delete(
        f"/api/v1/knowledge-base/{data['article_b']}",
        headers=auth(data["token_b"]),
    )

    assert response.status_code == 403


def test_tenant_cannot_delete_another_tenants_article(client, data):
    response = client.delete(
        f"/api/v1/knowledge-base/{data['article_a']}",
        headers=auth(data["token_admin_b"]),
    )

    assert response.status_code == 404


def test_deleting_article_retires_rag_document_and_chunks(
    client,
    data,
    db_session,
    monkeypatch,
):
    class FakeTokenizer:
        def encode(self, value, add_special_tokens=False):
            return value.split()

        def decode(self, token_ids, skip_special_tokens=True):
            return " ".join(token_ids)

    class FakeModel:
        tokenizer = FakeTokenizer()

        def encode(
            self,
            texts,
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=False,
        ):
            import numpy as np
            return np.ones((len(texts), 384), dtype=np.float32)

    monkeypatch.setattr(
        rag_ingestion,
        "get_embedding_model",
        lambda: FakeModel(),
    )

    rag_ingestion.ingest_knowledge_articles(
        db_session,
        data["tenant_b"],
    )

    document = db_session.scalar(
        select(RagDocument).where(
            RagDocument.tenant_id == data["tenant_b"],
            RagDocument.external_id == str(data["article_b"]),
            RagDocument.is_current.is_(True),
        )
    )

    assert document is not None

    document_id = document.id

    chunk_count_before = db_session.scalar(
        select(func.count(RagChunk.id)).where(
            RagChunk.document_id == document_id
        )
    )

    assert chunk_count_before > 0

    response = client.delete(
        f"/api/v1/knowledge-base/{data['article_b']}",
        headers=auth(data["token_admin_b"]),
    )

    assert response.status_code == 204

    db_session.expire_all()

    deleted_document = db_session.get(
        RagDocument,
        document_id,
    )

    remaining_chunks = db_session.scalar(
        select(func.count(RagChunk.id)).where(
            RagChunk.document_id == document_id
        )
    )

    deleted_article = db_session.get(
        KnowledgeArticle,
        data["article_b"],
    )

    assert deleted_article is None
    assert deleted_document.is_current is False
    assert deleted_document.status == "deleted"
    assert remaining_chunks == 0


def test_deleting_article_preserves_history_and_removes_all_version_chunks(
    client,
    data,
    db_session,
    monkeypatch,
):
    import numpy as np

    from sqlalchemy import select, func

    from app.models.knowledge_article import KnowledgeArticle
    from app.models.rag import RagChunk, RagDocument, RagIngestionJob
    from app.services import rag_ingestion

    class FakeTokenizer:
        def encode(self, value, add_special_tokens=False):
            return value.split()

        def decode(self, token_ids, skip_special_tokens=True):
            return " ".join(token_ids)

    class FakeModel:
        tokenizer = FakeTokenizer()

        def encode(
            self,
            texts,
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=False,
        ):
            return np.ones((len(texts), 384), dtype=np.float32)

    monkeypatch.setattr(
        rag_ingestion,
        "get_embedding_model",
        lambda: FakeModel(),
    )

    # Create version 1.
    rag_ingestion.ingest_knowledge_articles(
        db_session,
        data["tenant_b"],
    )

    # Update the article and create version 2.
    article = db_session.get(
        KnowledgeArticle,
        data["article_b"],
    )
    article.content = "Updated article content for version two."
    db_session.commit()

    rag_ingestion.ingest_knowledge_articles(
        db_session,
        data["tenant_b"],
    )

    documents = db_session.scalars(
        select(RagDocument)
        .where(
            RagDocument.tenant_id == data["tenant_b"],
            RagDocument.external_id == str(data["article_b"]),
        )
        .order_by(RagDocument.version)
    ).all()

    assert len(documents) == 2
    assert documents[0].version == 1
    assert documents[1].version == 2

    document_ids = [document.id for document in documents]

    job_count_before = db_session.scalar(
        select(func.count(RagIngestionJob.id)).where(
            RagIngestionJob.tenant_id == data["tenant_b"],
            RagIngestionJob.document_id.in_(document_ids),
        )
    )

    assert job_count_before == 2

    # Delete through the authenticated API.
    response = client.delete(
        f"/api/v1/knowledge-base/{data['article_b']}",
        headers=auth(data["token_admin_b"]),
    )

    assert response.status_code == 204

    db_session.expire_all()

    # Historical documents must remain.
    preserved_documents = db_session.scalars(
        select(RagDocument)
        .where(RagDocument.id.in_(document_ids))
        .order_by(RagDocument.version)
    ).all()

    assert len(preserved_documents) == 2
    assert preserved_documents[0].status == "superseded"
    assert preserved_documents[0].is_current is False
    assert preserved_documents[1].status == "deleted"
    assert preserved_documents[1].is_current is False

    # No searchable chunks should remain for either version.
    remaining_chunks = db_session.scalar(
        select(func.count(RagChunk.id)).where(
            RagChunk.document_id.in_(document_ids)
        )
    )

    assert remaining_chunks == 0

    # Ingestion job history must remain.
    preserved_jobs = db_session.scalar(
        select(func.count(RagIngestionJob.id)).where(
            RagIngestionJob.tenant_id == data["tenant_b"],
            RagIngestionJob.document_id.in_(document_ids),
        )
    )

    assert preserved_jobs == 2


def test_agent_can_list_published_articles(client, data):
    response = client.get(
        "/api/v1/knowledge-base",
        headers=auth(data["token_b"]),
    )

    assert response.status_code == 200
    assert all(article["is_published"] for article in response.json())


def test_viewer_can_list_published_articles(client, data):
    response = client.get(
        "/api/v1/knowledge-base",
        headers=auth(data["token_viewer_b"]),
    )

    assert response.status_code == 200
    assert all(article["is_published"] for article in response.json())


def test_agent_cannot_read_unpublished_article(
    client, data, db_session
):
    article = db_session.get(
        KnowledgeArticle,
        data["article_b"],
    )
    article.is_published = False
    db_session.commit()

    response = client.get(
        f"/api/v1/knowledge-base/{data['article_b']}",
        headers=auth(data["token_b"]),
    )

    assert response.status_code == 404


def test_viewer_cannot_read_unpublished_article(
    client, data, db_session
):
    article = db_session.get(
        KnowledgeArticle,
        data["article_b"],
    )
    article.is_published = False
    db_session.commit()

    response = client.get(
        f"/api/v1/knowledge-base/{data['article_b']}",
        headers=auth(data["token_viewer_b"]),
    )

    assert response.status_code == 404


def test_admin_can_read_unpublished_article(
    client, data, db_session
):
    article = db_session.get(
        KnowledgeArticle,
        data["article_b"],
    )
    article.is_published = False
    db_session.commit()

    response = client.get(
        f"/api/v1/knowledge-base/{data['article_b']}",
        headers=auth(data["token_admin_b"]),
    )

    assert response.status_code == 200
    assert response.json()["is_published"] is False


def test_tenant_cannot_read_another_tenants_article(client, data):
    response = client.get(
        f"/api/v1/knowledge-base/{data['article_a']}",
        headers=auth(data["token_admin_b"]),
    )

    assert response.status_code == 404


def test_agent_cannot_create_knowledge_article(client, data):
    response = client.post(
        "/api/v1/knowledge-base",
        headers=auth(data["token_b"]),
        json={
            "title": "Agent-created article",
            "content": "This should be rejected.",
            "is_published": True,
        },
    )

    assert response.status_code == 403


def test_viewer_cannot_create_knowledge_article(client, data):
    response = client.post(
        "/api/v1/knowledge-base",
        headers=auth(data["token_viewer_b"]),
        json={
            "title": "Viewer-created article",
            "content": "This should be rejected.",
            "is_published": True,
        },
    )

    assert response.status_code == 403


def test_agent_cannot_update_knowledge_article(client, data):
    response = client.patch(
        f"/api/v1/knowledge-base/{data['article_b']}",
        headers=auth(data["token_b"]),
        json={"title": "Unauthorized update"},
    )

    assert response.status_code == 403


def test_viewer_cannot_update_knowledge_article(client, data):
    response = client.patch(
        f"/api/v1/knowledge-base/{data['article_b']}",
        headers=auth(data["token_viewer_b"]),
        json={"title": "Unauthorized update"},
    )

    assert response.status_code == 403


def test_non_admin_cannot_request_unpublished_articles(
    client, data, db_session
):
    article = db_session.get(
        KnowledgeArticle,
        data["article_b"],
    )
    article.is_published = False
    db_session.commit()

    response = client.get(
        "/api/v1/knowledge-base?published_only=false",
        headers=auth(data["token_b"]),
    )

    assert response.status_code == 200
    assert all(article["is_published"] for article in response.json())


def test_unpublishing_article_removes_rag_chunks(
    client,
    data,
    db_session,
    monkeypatch,
):
    import numpy as np

    class FakeTokenizer:
        def encode(self, value, add_special_tokens=False):
            return value.split()

        def decode(self, token_ids, skip_special_tokens=True):
            return " ".join(token_ids)

    class FakeModel:
        tokenizer = FakeTokenizer()

        def encode(
            self,
            texts,
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=False,
        ):
            return np.ones((len(texts), 384), dtype=np.float32)

    monkeypatch.setattr(
        rag_ingestion,
        "get_embedding_model",
        lambda: FakeModel(),
    )

    # First, ingest the published article.
    stats = rag_ingestion.ingest_knowledge_articles(
        db_session,
        data["tenant_b"],
    )

    assert stats["failed"] == 0

    document = db_session.scalar(
        select(RagDocument).where(
            RagDocument.tenant_id == data["tenant_b"],
            RagDocument.external_id == str(data["article_b"]),
            RagDocument.is_current.is_(True),
        )
    )

    assert document is not None

    document_id = document.id

    chunks_before = db_session.scalar(
        select(func.count(RagChunk.id)).where(
            RagChunk.tenant_id == data["tenant_b"],
            RagChunk.document_id == document_id,
        )
    )

    assert chunks_before > 0

    # Unpublish the article as an administrator.
    response = client.patch(
        f"/api/v1/knowledge-base/{data['article_b']}",
        headers=auth(data["token_admin_b"]),
        json={"is_published": False},
    )

    assert response.status_code == 200

    # Synchronize the RAG index.
    stats = rag_ingestion.ingest_knowledge_articles(
        db_session,
        data["tenant_b"],
    )

    assert stats["failed"] == 0
    assert stats["articles_unpublished"] == 1

    db_session.expire_all()

    retired_document = db_session.get(
        RagDocument,
        document_id,
    )

    remaining_chunks = db_session.scalar(
        select(func.count(RagChunk.id)).where(
            RagChunk.tenant_id == data["tenant_b"],
            RagChunk.document_id == document_id,
        )
    )

    assert retired_document.is_current is False
    assert retired_document.status == "unpublished"
    assert remaining_chunks == 0
