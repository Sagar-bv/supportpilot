
import numpy as np
import pytest
from sqlalchemy import select, func

from app.models.knowledge_article import KnowledgeArticle
from app.models.rag import RagChunk, RagDocument, RagIngestionJob
from app.services import rag_ingestion
from sqlalchemy import text
from sqlalchemy.orm import sessionmaker
from sqlalchemy import create_engine
import time
from threading import Event, Lock
from concurrent.futures import ThreadPoolExecutor
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker


class FakeTokenizer:
    def encode(self, text, add_special_tokens=False):
        return text.split()

    def decode(self, token_ids, skip_special_tokens=True):
        return " ".join(token_ids)


class FakeEmbeddingModel:
    tokenizer = FakeTokenizer()

    def encode(
        self,
        texts,
        normalize_embeddings=True,
        convert_to_numpy=True,
        show_progress_bar=False,
    ):
        return np.ones((len(texts), 384), dtype=np.float32)


class FailingEmbeddingModel(FakeEmbeddingModel):
    def encode(self, *args, **kwargs):
        raise RuntimeError("Simulated embedding failure")


@pytest.fixture
def fake_embedding_model(monkeypatch):
    model = FakeEmbeddingModel()
    monkeypatch.setattr(
        rag_ingestion,
        "get_embedding_model",
        lambda: model,
    )
    return model


def test_validate_tenant_id_rejects_invalid_values():
    for value in (True, False, 0, -1, 1.5, "10", None, 2_147_483_648):
        with pytest.raises(ValueError):
            rag_ingestion._validate_tenant_id(value)


@pytest.mark.parametrize("tenant_id", [1, 10, 2_147_483_647])
def test_validate_tenant_id_accepts_positive_integers(tenant_id):
    rag_ingestion._validate_tenant_id(tenant_id)


def test_ingestion_creates_document_and_chunks(
    db_session,
    data,
    fake_embedding_model,
):
    result = rag_ingestion.ingest_knowledge_articles(
        db_session,
        data["tenant_a"],
    )

    document = db_session.scalar(
        select(RagDocument).where(
            RagDocument.tenant_id == data["tenant_a"],
            RagDocument.external_id == str(data["article_a"]),
            RagDocument.is_current.is_(True),
        )
    )

    assert result["documents_created"] == 1
    assert result["failed"] == 0
    assert document is not None
    assert document.status == "indexed"

    chunks = db_session.scalars(
        select(RagChunk).where(
            RagChunk.document_id == document.id
        )
    ).all()

    assert len(chunks) >= 1
    assert all(chunk.embedding is not None for chunk in chunks)


def test_ingestion_skips_unchanged_document(
    db_session,
    data,
    fake_embedding_model,
):
    first = rag_ingestion.ingest_knowledge_articles(
        db_session,
        data["tenant_a"],
    )

    second = rag_ingestion.ingest_knowledge_articles(
        db_session,
        data["tenant_a"],
    )

    assert first["documents_created"] == 1
    assert second["documents_created"] == 0
    assert second["documents_skipped"] == 1

    document_count = db_session.scalar(
        select(func.count(RagDocument.id)).where(
            RagDocument.tenant_id == data["tenant_a"],
            RagDocument.external_id == str(data["article_a"]),
        )
    )

    assert document_count == 1


def test_ingestion_creates_new_version_after_article_update(
    db_session,
    data,
    fake_embedding_model,
):
    rag_ingestion.ingest_knowledge_articles(
        db_session,
        data["tenant_a"],
    )

    article = db_session.get(
        KnowledgeArticle,
        data["article_a"],
    )
    article.content = "Updated synthetic knowledge article."
    db_session.commit()

    result = rag_ingestion.ingest_knowledge_articles(
        db_session,
        data["tenant_a"],
    )

    documents = db_session.scalars(
        select(RagDocument)
        .where(
            RagDocument.tenant_id == data["tenant_a"],
            RagDocument.external_id == str(data["article_a"]),
        )
        .order_by(RagDocument.version)
    ).all()

    assert result["documents_created"] == 1
    assert len(documents) == 2
    assert documents[0].is_current is False
    assert documents[1].is_current is True
    assert documents[1].version == 2


def test_unpublishing_article_removes_chunks_from_all_versions(
    db_session,
    data,
    fake_embedding_model,
):
    # First ingestion creates version 1.
    rag_ingestion.ingest_knowledge_articles(
        db_session,
        data["tenant_a"],
    )

    article = db_session.get(
        KnowledgeArticle,
        data["article_a"],
    )

    # Change content to force creation of version 2.
    article.title = "Updated knowledge article"
    article.content = "Updated content for the second document version."
    db_session.commit()

    rag_ingestion.ingest_knowledge_articles(
        db_session,
        data["tenant_a"],
    )

    documents = db_session.scalars(
        select(RagDocument)
        .where(
            RagDocument.tenant_id == data["tenant_a"],
            RagDocument.external_id == str(data["article_a"]),
        )
        .order_by(RagDocument.version)
    ).all()

    assert len(documents) == 2
    assert [document.version for document in documents] == [1, 2]

    document_ids = [document.id for document in documents]

    chunks_before = db_session.scalar(
        select(func.count(RagChunk.id)).where(
            RagChunk.tenant_id == data["tenant_a"],
            RagChunk.document_id.in_(document_ids),
        )
    )

    assert chunks_before > 0

    # Unpublish the article.
    article.is_published = False
    db_session.commit()

    result = rag_ingestion.ingest_knowledge_articles(
        db_session,
        data["tenant_a"],
    )

    # Both document records must remain.
    retained_documents = db_session.scalars(
        select(RagDocument)
        .where(
            RagDocument.tenant_id == data["tenant_a"],
            RagDocument.external_id == str(data["article_a"]),
        )
        .order_by(RagDocument.version)
    ).all()

    chunks_after = db_session.scalar(
        select(func.count(RagChunk.id)).where(
            RagChunk.tenant_id == data["tenant_a"],
            RagChunk.document_id.in_(document_ids),
        )
    )

    assert result["articles_unpublished"] == 1
    assert len(retained_documents) == 2
    assert retained_documents[0].version == 1
    assert retained_documents[1].version == 2

    assert retained_documents[0].is_current is False
    assert retained_documents[1].is_current is False
    assert retained_documents[1].status == "unpublished"

    assert chunks_after == 0


def test_embedding_failure_is_recorded_without_creating_document(
    db_session,
    data,
    monkeypatch,
):
    monkeypatch.setattr(
        rag_ingestion,
        "get_embedding_model",
        lambda: FailingEmbeddingModel(),
    )

    result = rag_ingestion.ingest_knowledge_articles(
        db_session,
        data["tenant_a"],
    )

    assert result["failed"] == 1
    assert result["documents_created"] == 0

    failed_job = db_session.scalar(
        select(RagIngestionJob).where(
            RagIngestionJob.tenant_id == data["tenant_a"],
            RagIngestionJob.status == "failed",
        )
    )

    assert failed_job is not None
    assert "Simulated embedding failure" in failed_job.error_message

    document_count = db_session.scalar(
        select(func.count(RagDocument.id)).where(
            RagDocument.tenant_id == data["tenant_a"],
            RagDocument.external_id == str(data["article_a"]),
        )
    )

    assert document_count == 0


def test_heading_only_article_fails_ingestion_without_creating_chunks(
    db_session,
    data,
    fake_embedding_model,
):
    article = db_session.get(
        KnowledgeArticle,
        data["article_a"],
    )
    article.content = "## Security\n### Passwords"
    db_session.commit()

    result = rag_ingestion.ingest_knowledge_articles(
        db_session,
        data["tenant_a"],
    )

    assert result["failed"] == 1
    assert result["documents_created"] == 0

    failed_job = db_session.scalar(
        select(RagIngestionJob).where(
            RagIngestionJob.tenant_id == data["tenant_a"],
            RagIngestionJob.status == "failed",
        )
    )

    assert failed_job is not None

    document_count = db_session.scalar(
        select(func.count(RagDocument.id)).where(
            RagDocument.tenant_id == data["tenant_a"],
            RagDocument.external_id == str(data["article_a"]),
        )
    )

    chunk_count = db_session.scalar(
        select(func.count(RagChunk.id)).where(
            RagChunk.tenant_id == data["tenant_a"],
        )
    )

    assert document_count == 0
    assert chunk_count == 0


def test_ingestion_does_not_index_another_tenants_articles(
    db_session,
    data,
    fake_embedding_model,
):
    result = rag_ingestion.ingest_knowledge_articles(
        db_session,
        data["tenant_a"],
    )

    tenant_a_documents = db_session.scalars(
        select(RagDocument).where(
            RagDocument.tenant_id == data["tenant_a"],
        )
    ).all()

    tenant_b_documents = db_session.scalars(
        select(RagDocument).where(
            RagDocument.tenant_id == data["tenant_b"],
        )
    ).all()

    assert result["documents_created"] == 1
    assert len(tenant_a_documents) == 1
    assert tenant_b_documents == []


def test_advisory_lock_blocks_another_session_for_same_tenant(
    db_session,
    test_database_url,
    data,
):
    engine = create_engine(test_database_url, pool_pre_ping=True)
    TestSession = sessionmaker(bind=engine, autoflush=False)

    second_session = TestSession()

    try:
        tenant_id = data["tenant_a"]

        rag_ingestion._lock_tenant_ingestion(db_session, tenant_id)

        locked = second_session.execute(
            text("""
                SELECT pg_try_advisory_xact_lock(:namespace, :tenant_id)
            """),
            {
                "namespace": rag_ingestion.RAG_INGESTION_LOCK_NAMESPACE,
                "tenant_id": tenant_id,
            },
        ).scalar_one()

        assert locked is False

        # Releasing the first transaction releases its advisory lock.
        db_session.rollback()

        acquired = second_session.execute(
            text("""
                SELECT pg_try_advisory_xact_lock(:namespace, :tenant_id)
            """),
            {
                "namespace": rag_ingestion.RAG_INGESTION_LOCK_NAMESPACE,
                "tenant_id": tenant_id,
            },
        ).scalar_one()

        assert acquired is True

    finally:
        second_session.rollback()
        second_session.close()
        engine.dispose()


def test_advisory_locks_are_independent_between_tenants(
    db_session,
    test_database_url,
    data,
):
    engine = create_engine(test_database_url, pool_pre_ping=True)
    TestSession = sessionmaker(bind=engine, autoflush=False)

    second_session = TestSession()

    try:
        rag_ingestion._lock_tenant_ingestion(
            db_session,
            data["tenant_a"],
        )

        # A different tenant should be able to acquire its own lock.
        acquired = second_session.execute(
            text("""
                SELECT pg_try_advisory_xact_lock(:namespace, :tenant_id)
            """),
            {
                "namespace": rag_ingestion.RAG_INGESTION_LOCK_NAMESPACE,
                "tenant_id": data["tenant_b"],
            },
        ).scalar_one()

        assert acquired is True

    finally:
        db_session.rollback()
        second_session.rollback()
        second_session.close()
        engine.dispose()


def test_concurrent_ingestion_same_tenant_creates_one_version(
    test_database_url,
    data,
    monkeypatch,
):
    engine = create_engine(test_database_url, pool_pre_ping=True)
    TestSession = sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
    )

    first_encode_started = Event()
    release_first_encode = Event()
    encode_lock = Lock()
    encode_calls = 0

    class BlockingEmbeddingModel(FakeEmbeddingModel):
        def encode(
            self,
            texts,
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=False,
        ):
            nonlocal encode_calls

            with encode_lock:
                encode_calls += 1
                current_call = encode_calls

            if current_call == 1:
                first_encode_started.set()

                if not release_first_encode.wait(timeout=15):
                    raise RuntimeError(
                        "Timed out waiting to release embedding")

            return np.ones(
                (len(texts), 384),
                dtype=np.float32,
            )

    monkeypatch.setattr(
        rag_ingestion,
        "get_embedding_model",
        lambda: BlockingEmbeddingModel(),
    )

    def run_ingestion():
        session = TestSession()
        try:
            return rag_ingestion.ingest_knowledge_articles(
                session,
                data["tenant_a"],
            )
        finally:
            session.close()

    try:
        with ThreadPoolExecutor(max_workers=2) as executor:
            first_future = executor.submit(run_ingestion)

            # Ensure worker 1 holds the advisory lock and is embedding.
            assert first_encode_started.wait(timeout=10)

            second_future = executor.submit(run_ingestion)

            # Confirm worker 2 is waiting for the same advisory lock.
            waiting_count = 0
            deadline = time.monotonic() + 10

            with engine.connect() as monitor:
                while time.monotonic() < deadline:
                    waiting_count = monitor.execute(
                        text("""
                            SELECT COUNT(*)
                            FROM pg_locks
                            WHERE locktype = 'advisory'
                              AND classid = CAST(:namespace AS oid)
                              AND objid = CAST(:tenant_id AS oid)
                              AND objsubid = 2
                              AND granted IS FALSE
                        """),
                        {
                            "namespace": (
                                rag_ingestion.RAG_INGESTION_LOCK_NAMESPACE
                            ),
                            "tenant_id": data["tenant_a"],
                        },
                    ).scalar_one()

                    if waiting_count >= 1:
                        break

                    time.sleep(0.02)

            try:
                assert waiting_count >= 1, (
                    "Second ingestion worker did not wait "
                    "for the tenant advisory lock"
                )
            finally:
                # Always release worker 1, including when an assertion fails.
                release_first_encode.set()

            first_result = first_future.result(timeout=20)
            second_result = second_future.result(timeout=20)

        assert first_result["documents_created"] == 1
        assert second_result["documents_created"] == 0
        assert second_result["documents_skipped"] == 1
        assert first_result["failed"] == 0
        assert second_result["failed"] == 0
        assert encode_calls == 1

        with TestSession() as verify:
            documents = verify.scalars(
                select(RagDocument).where(
                    RagDocument.tenant_id == data["tenant_a"],
                    RagDocument.external_id == str(data["article_a"]),
                )
            ).all()

            current_documents = [
                document
                for document in documents
                if document.is_current
            ]

            assert len(documents) == 1
            assert len(current_documents) == 1
            assert current_documents[0].version == 1
            assert current_documents[0].status == "indexed"

    finally:
        release_first_encode.set()
        engine.dispose()


def test_ingestion_reconciles_deleted_article_and_all_its_versions(
    db_session,
    data,
    fake_embedding_model,
):
    # First ingestion creates version 1.
    rag_ingestion.ingest_knowledge_articles(
        db_session,
        data["tenant_a"],
    )

    # Update the article to create version 2.
    article = db_session.get(
        KnowledgeArticle,
        data["article_a"],
    )
    article.content = "Updated content for the second version."
    db_session.commit()

    rag_ingestion.ingest_knowledge_articles(
        db_session,
        data["tenant_a"],
    )

    documents = db_session.scalars(
        select(RagDocument)
        .where(
            RagDocument.tenant_id == data["tenant_a"],
            RagDocument.external_id == str(data["article_a"]),
        )
        .order_by(RagDocument.version)
    ).all()

    assert len(documents) == 2

    document_ids = [document.id for document in documents]

    chunks_before = db_session.scalar(
        select(func.count(RagChunk.id)).where(
            RagChunk.document_id.in_(document_ids)
        )
    )
    assert chunks_before > 0

    jobs_before = db_session.scalar(
        select(func.count(RagIngestionJob.id)).where(
            RagIngestionJob.tenant_id == data["tenant_a"],
            RagIngestionJob.document_id.in_(document_ids),
        )
    )
    assert jobs_before == 2

    # Simulate deletion outside the Knowledge Base API.
    db_session.delete(article)
    db_session.commit()

    # The next ingestion run should discover and reconcile the deletion.
    result = rag_ingestion.ingest_knowledge_articles(
        db_session,
        data["tenant_a"],
    )

    db_session.expire_all()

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

    remaining_chunks = db_session.scalar(
        select(func.count(RagChunk.id)).where(
            RagChunk.document_id.in_(document_ids)
        )
    )
    assert remaining_chunks == 0

    preserved_jobs = db_session.scalar(
        select(func.count(RagIngestionJob.id)).where(
            RagIngestionJob.tenant_id == data["tenant_a"],
            RagIngestionJob.document_id.in_(document_ids),
        )
    )
    assert preserved_jobs == 2

    assert result["articles_deleted"] == 1


def test_deleted_article_reconciliation_is_idempotent(
    db_session,
    data,
    fake_embedding_model,
):
    rag_ingestion.ingest_knowledge_articles(
        db_session,
        data["tenant_a"],
    )

    article = db_session.get(
        KnowledgeArticle,
        data["article_a"],
    )
    db_session.delete(article)
    db_session.commit()

    first_result = rag_ingestion.ingest_knowledge_articles(
        db_session,
        data["tenant_a"],
    )

    second_result = rag_ingestion.ingest_knowledge_articles(
        db_session,
        data["tenant_a"],
    )

    assert first_result["articles_deleted"] == 1
    assert second_result["articles_deleted"] == 0

    document = db_session.scalar(
        select(RagDocument).where(
            RagDocument.tenant_id == data["tenant_a"],
            RagDocument.external_id == str(data["article_a"]),
        )
    )

    assert document is not None
    assert document.is_current is False
    assert document.status == "deleted"


def test_reconciliation_does_not_affect_another_tenant(
    db_session,
    data,
    fake_embedding_model,
):
    # Create an indexed document for tenant B.
    rag_ingestion.ingest_knowledge_articles(
        db_session,
        data["tenant_b"],
    )

    tenant_b_document = db_session.scalar(
        select(RagDocument).where(
            RagDocument.tenant_id == data["tenant_b"],
            RagDocument.external_id == str(data["article_b"]),
            RagDocument.is_current.is_(True),
        )
    )

    assert tenant_b_document is not None

    document_id = tenant_b_document.id

    # Delete tenant B's article directly.
    article_b = db_session.get(
        KnowledgeArticle,
        data["article_b"],
    )
    db_session.delete(article_b)
    db_session.commit()

    # Reconcile tenant A only.
    rag_ingestion.ingest_knowledge_articles(
        db_session,
        data["tenant_a"],
    )

    db_session.expire_all()

    # Tenant B's document must remain untouched.
    preserved_document = db_session.get(
        RagDocument,
        document_id,
    )

    assert preserved_document is not None
    assert preserved_document.is_current is True
    assert preserved_document.status == "indexed"

    chunk_count = db_session.scalar(
        select(func.count(RagChunk.id)).where(
            RagChunk.document_id == document_id
        )
    )

    assert chunk_count > 0


def test_oversized_chunks_preserve_heading_context():
    tokenizer = FakeTokenizer()

    heading = "## Refund Policy"
    body = "refund details " * 300
    section = f"{heading}\n{body}"

    chunks = rag_ingestion.split_into_chunks(
        section,
        tokenizer,
    )

    assert len(chunks) > 1

    for chunk in chunks:
        assert heading in chunk
        assert len(tokenizer.encode(
            chunk,
            add_special_tokens=False,
        )) <= rag_ingestion.CHUNK_TOKENS


def test_document_title_is_not_created_as_standalone_chunk():
    tokenizer = FakeTokenizer()

    text = """# Account Security Guide

## Password Security

Use a strong and unique password for your account.

## Account Recovery

Contact the support team to recover access to your account."""

    chunks = rag_ingestion.split_into_chunks(text, tokenizer)

    assert len(chunks) >= 1

    for chunk in chunks:
        assert chunk.strip() != "# Account Security Guide"


def test_oversized_heading_preserves_original_markdown_format():
    tokenizer = FakeTokenizer()

    heading = "## Password Security"
    body = "password recovery instructions " * 300

    chunks = rag_ingestion.split_into_chunks(
        f"{heading}\n{body}",
        tokenizer,
    )

    assert len(chunks) > 1

    for chunk in chunks:
        assert heading in chunk
        assert "# # password security" not in chunk
        assert len(
            tokenizer.encode(chunk, add_special_tokens=False)
        ) <= rag_ingestion.CHUNK_TOKENS


def test_force_reindex_creates_new_version_without_content_change(
    db_session,
    data,
    fake_embedding_model,
):
    first = rag_ingestion.ingest_knowledge_articles(
        db_session,
        data["tenant_a"],
    )

    original_document = db_session.scalar(
        select(RagDocument).where(
            RagDocument.tenant_id == data["tenant_a"],
            RagDocument.external_id == str(data["article_a"]),
            RagDocument.is_current.is_(True),
        )
    )

    original_chunks = db_session.scalars(
        select(RagChunk).where(
            RagChunk.document_id == original_document.id
        )
    ).all()

    original_chunk_ids = {chunk.id for chunk in original_chunks}

    result = rag_ingestion.ingest_knowledge_articles(
        db_session,
        data["tenant_a"],
        target_article_ids={data["article_a"]},
        force_reindex=True,
    )

    documents = db_session.scalars(
        select(RagDocument)
        .where(
            RagDocument.tenant_id == data["tenant_a"],
            RagDocument.external_id == str(data["article_a"]),
        )
        .order_by(RagDocument.version)
    ).all()

    new_chunks = db_session.scalars(
        select(RagChunk).where(
            RagChunk.document_id == documents[1].id
        )
    ).all()

    assert first["documents_created"] == 1
    assert result["documents_created"] == 1
    assert result["documents_skipped"] == 0

    assert len(documents) == 2
    assert documents[0].version == 1
    assert documents[1].version == 2

    assert documents[0].is_current is False
    assert documents[0].status == "superseded"

    assert documents[1].is_current is True
    assert documents[1].status == "indexed"

    assert documents[0].content_hash == documents[1].content_hash

    # Historical chunks remain available.
    assert original_chunk_ids.issubset(
        {chunk.id for chunk in db_session.scalars(
            select(RagChunk).where(
                RagChunk.document_id == documents[0].id
            )
        ).all()}
    )

    # The new version has freshly generated chunks.
    assert len(new_chunks) >= 1
    assert all(chunk.embedding is not None for chunk in new_chunks)


def test_force_reindex_requires_explicit_article_ids(
    db_session,
    data,
    fake_embedding_model,
):
    with pytest.raises(ValueError, match="explicit target_article_ids"):
        rag_ingestion.ingest_knowledge_articles(
            db_session,
            data["tenant_a"],
            force_reindex=True,
        )
