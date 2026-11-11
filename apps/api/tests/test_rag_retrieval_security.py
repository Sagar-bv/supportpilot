
import hashlib
from unittest.mock import Mock, patch
from uuid import uuid4
import numpy as np

import pytest
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker

from app.models import KnowledgeArticle, RagChunk, RagDocument, RagSource
from app.models.rag import EMBEDDING_DIMENSIONS, EMBEDDING_MODEL
from app.services.rag_retrieval import hybrid_search


@pytest.fixture
def retrieval_context(test_database_url, data):
    """
    Insert synthetic RAG records into supportpilot_test only.
    The existing shared data fixture supplies two test tenants.
    """
    assert make_url(test_database_url).database == "supportpilot_test"

    engine = create_engine(test_database_url, pool_pre_ping=True)
    TestSession = sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
    )
    db = TestSession()

    suffix = uuid4().hex[:12]
    records = []

    def add_article(tenant_id, title, published=True):
        article = KnowledgeArticle(
            tenant_id=tenant_id,
            title=f"{title} {suffix}",
            content=f"Synthetic retrieval content for {title} {suffix}",
            is_published=published,
        )
        db.add(article)
        db.flush()

        source = RagSource(
            tenant_id=tenant_id,
            source_type="knowledge_article",
            source_key=f"retrieval-test-{title}-{suffix}",
            name=f"Retrieval test source {suffix}",
            is_active=True,
        )
        db.add(source)
        db.flush()

        content_hash = hashlib.sha256(
            article.content.encode("utf-8")
        ).hexdigest()

        document = RagDocument(
            tenant_id=tenant_id,
            source_id=source.id,
            external_id=str(article.id),
            version=1,
            title=article.title,
            content=article.content,
            content_hash=content_hash,
            status="indexed",
            is_current=True,
            metadata_json={"test": True},
        )
        db.add(document)
        db.flush()

        # A deterministic nonzero 384-dimensional vector.
        embedding = [0.0] * EMBEDDING_DIMENSIONS
        embedding[0] = 1.0

        chunk = RagChunk(
            tenant_id=tenant_id,
            document_id=document.id,
            chunk_index=0,
            content=article.content,
            token_count=8,
            embedding=embedding,
            embedding_model=EMBEDDING_MODEL,
            metadata_json={"test": True},
        )
        db.add(chunk)
        db.flush()

        records.append(
            {
                "article_id": article.id,
                "source_id": source.id,
                "document_id": document.id,
                "chunk_id": chunk.id,
            }
        )
        return article, source, document, chunk

    try:
        own = add_article(
            data["tenant_b"],
            "Tenant B published retrieval article",
        )
        foreign = add_article(
            data["tenant_a"],
            "Tenant A foreign retrieval article",
        )
        unpublished = add_article(
            data["tenant_b"],
            "Tenant B unpublished retrieval article",
            published=False,
        )

        # These changes target only the synthetic source/document records.
        unpublished[1].is_active = False

        db.commit()

        yield {
            "db": db,
            "tenant_a": data["tenant_a"],
            "tenant_b": data["tenant_b"],
            "own": own,
            "foreign": foreign,
            "unpublished": unpublished,
            "records": records,
        }

    finally:
        db.rollback()

        # Explicitly delete only the synthetic records we created.
        for record in reversed(records):
            db.query(RagChunk).filter(
                RagChunk.id == record["chunk_id"]
            ).delete(synchronize_session=False)

        for record in reversed(records):
            db.query(RagDocument).filter(
                RagDocument.id == record["document_id"]
            ).delete(synchronize_session=False)

        for record in reversed(records):
            db.query(RagSource).filter(
                RagSource.id == record["source_id"]
            ).delete(synchronize_session=False)

        for record in reversed(records):
            db.query(KnowledgeArticle).filter(
                KnowledgeArticle.id == record["article_id"]
            ).delete(synchronize_session=False)

        db.commit()
        db.close()
        engine.dispose()


def mock_embedding_model():
    model = Mock()
    model.get_embedding_dimension.return_value = EMBEDDING_DIMENSIONS

    # Return a NumPy array because hybrid_search() calls .tolist().
    vector = np.zeros(EMBEDDING_DIMENSIONS, dtype=np.float32)
    vector[0] = 1.0

    model.encode.return_value = vector
    return model


def test_hybrid_search_returns_only_published_current_tenant_documents(
    retrieval_context,
):
    context = retrieval_context
    model = mock_embedding_model()

    with patch(
        "app.services.rag_retrieval.get_embedding_model",
        return_value=model,
    ):
        result = hybrid_search(
            db=context["db"],
            query="retrieval security test",
            tenant_id=context["tenant_b"],
            top_k=10,
            candidate_k=10,
        )

    returned_ids = {
        item["document_id"] for item in result["results"]
    }

    own_document_id = context["own"][2].id
    foreign_document_id = context["foreign"][2].id
    unpublished_document_id = context["unpublished"][2].id

    assert own_document_id in returned_ids
    assert foreign_document_id not in returned_ids
    assert unpublished_document_id not in returned_ids

    assert all(
        item["source_type"] == "knowledge_article"
        for item in result["results"]
    )


def test_hybrid_search_uses_requested_tenant(retrieval_context):
    context = retrieval_context
    model = mock_embedding_model()

    with patch(
        "app.services.rag_retrieval.get_embedding_model",
        return_value=model,
    ):
        result = hybrid_search(
            db=context["db"],
            query="retrieval security test",
            tenant_id=context["tenant_a"],
            top_k=10,
            candidate_k=10,
        )

    returned_ids = {
        item["document_id"] for item in result["results"]
    }

    assert context["foreign"][2].id in returned_ids
    assert context["own"][2].id not in returned_ids


def test_hybrid_search_excludes_inactive_sources(retrieval_context):
    context = retrieval_context
    article, source, document, chunk = context["own"]

    source.is_active = False
    context["db"].commit()

    model = mock_embedding_model()

    with patch(
        "app.services.rag_retrieval.get_embedding_model",
        return_value=model,
    ):
        result = hybrid_search(
            db=context["db"],
            query="retrieval security test",
            tenant_id=context["tenant_b"],
            top_k=10,
            candidate_k=10,
        )

    returned_ids = {
        item["document_id"] for item in result["results"]
    }

    assert document.id not in returned_ids


def test_hybrid_search_excludes_superseded_documents(retrieval_context):
    context = retrieval_context
    article, source, document, chunk = context["own"]

    document.is_current = False
    context["db"].commit()

    model = mock_embedding_model()

    with patch(
        "app.services.rag_retrieval.get_embedding_model",
        return_value=model,
    ):
        result = hybrid_search(
            db=context["db"],
            query="retrieval security test",
            tenant_id=context["tenant_b"],
            top_k=10,
            candidate_k=10,
        )

    returned_ids = {
        item["document_id"] for item in result["results"]
    }

    assert document.id not in returned_ids


def test_hybrid_search_excludes_non_indexed_documents(retrieval_context):
    context = retrieval_context
    article, source, document, chunk = context["own"]

    document.status = "pending"
    context["db"].commit()

    model = mock_embedding_model()

    with patch(
        "app.services.rag_retrieval.get_embedding_model",
        return_value=model,
    ):
        result = hybrid_search(
            db=context["db"],
            query="retrieval security test",
            tenant_id=context["tenant_b"],
            top_k=10,
            candidate_k=10,
        )

    returned_ids = {
        item["document_id"] for item in result["results"]
    }

    assert document.id not in returned_ids
