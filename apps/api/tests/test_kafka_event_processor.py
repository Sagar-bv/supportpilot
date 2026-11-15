from uuid import uuid4

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import sessionmaker
import numpy as np
from app.models.kafka_processed_event import KafkaProcessedEvent
from app.models.rag import RagChunk, RagDocument
from app.services import kafka_event_processor, rag_ingestion
from uuid import UUID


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


@pytest.fixture
def fake_embedding_model(monkeypatch):
    model = FakeEmbeddingModel()
    monkeypatch.setattr(
        rag_ingestion,
        "get_embedding_model",
        lambda: model,
    )
    return model


def test_replay_after_crash_before_atomic_commit(
    db_session,
    data,
    fake_embedding_model,
    monkeypatch,
):
    # Use the same test database, but give the processor
    # its own sessions, just as it does in production.
    TestSession = sessionmaker(
        bind=db_session.get_bind(),
        autoflush=False,
        autocommit=False,
    )

    monkeypatch.setattr(
        kafka_event_processor,
        "SessionLocal",
        TestSession,
    )

    event_id = uuid4()

    event = {
        "schema_version": 1,
        "event_id": str(event_id),
        "tenant_id": data["tenant_a"],
        "event_type": "knowledge_article.created",
        "aggregate_type": "knowledge_article",
        "aggregate_id": str(data["article_a"]),
        "payload": {
            "article_id": data["article_a"],
        },
    }

    real_ingestion = rag_ingestion.ingest_knowledge_articles

    def ingest_then_simulate_crash(
        db,
        tenant_id,
        *,
        commit_transaction=True,
    ):
        # Perform ingestion without committing the processor's transaction.
        real_ingestion(
            db,
            tenant_id,
            commit_transaction=commit_transaction,
        )

        # Simulate a crash before the processed marker and final commit.
        raise RuntimeError("Simulated crash before processed marker")

    monkeypatch.setattr(
        kafka_event_processor,
        "ingest_knowledge_articles",
        ingest_then_simulate_crash,
    )

    # First delivery: ingestion runs, then processor fails before commit.
    with pytest.raises(
        RuntimeError,
        match="Simulated crash before processed marker",
    ):
        kafka_event_processor.process_knowledge_article_event(event)

    # Verify that RAG data did not survive the processor rollback.
    db_session.expire_all()

    document_count_after_crash = db_session.scalar(
        select(func.count(RagDocument.id)).where(
            RagDocument.tenant_id == data["tenant_a"],
            RagDocument.external_id == str(data["article_a"]),
        )
    )

    chunk_count_after_crash = db_session.scalar(
        select(func.count(RagChunk.id)).where(
            RagChunk.tenant_id == data["tenant_a"],
        )
    )

    marker_after_crash = db_session.get(
        KafkaProcessedEvent,
        event_id,
    )

    # Neither ingestion data nor the processed marker should survive rollback.
    assert document_count_after_crash == 0
    assert chunk_count_after_crash == 0
    assert marker_after_crash is None

    # Restore normal ingestion and replay the same event.
    monkeypatch.setattr(
        kafka_event_processor,
        "ingest_knowledge_articles",
        real_ingestion,
    )

    result = kafka_event_processor.process_knowledge_article_event(event)

    assert result == "processed"

    # The replay must not create another document version or chunks.
    db_session.expire_all()

    document_count_after_replay = db_session.scalar(
        select(func.count(RagDocument.id)).where(
            RagDocument.tenant_id == data["tenant_a"],
            RagDocument.external_id == str(data["article_a"]),
        )
    )

    chunk_count_after_replay = db_session.scalar(
        select(func.count(RagChunk.id)).where(
            RagChunk.tenant_id == data["tenant_a"],
        )
    )

    marker_after_replay = db_session.get(
        KafkaProcessedEvent,
        event_id,
    )

    assert document_count_after_replay == 1
    assert chunk_count_after_replay >= 1
    assert marker_after_replay is not None
    assert marker_after_replay.tenant_id == data["tenant_a"]
    assert marker_after_replay.aggregate_id == str(data["article_a"])


def test_duplicate_event_does_not_repeat_rag_ingestion(
    db_session,
    data,
    fake_embedding_model,
    monkeypatch,
):
    TestSession = sessionmaker(
        bind=db_session.get_bind(),
        autoflush=False,
        autocommit=False,
    )

    monkeypatch.setattr(
        kafka_event_processor,
        "SessionLocal",
        TestSession,
    )

    event = {
        "schema_version": 1,
        "event_id": str(uuid4()),
        "tenant_id": data["tenant_a"],
        "event_type": "knowledge_article.created",
        "aggregate_type": "knowledge_article",
        "aggregate_id": str(data["article_a"]),
        "payload": {
            "article_id": data["article_a"],
        },
    }

    ingestion_calls = 0
    real_ingestion = kafka_event_processor.ingest_knowledge_articles

    def tracked_ingestion(
        db,
        tenant_id,
        *,
        commit_transaction=True,
    ):
        nonlocal ingestion_calls
        ingestion_calls += 1

        return real_ingestion(
            db,
            tenant_id,
            commit_transaction=commit_transaction,
        )

    monkeypatch.setattr(
        kafka_event_processor,
        "ingest_knowledge_articles",
        tracked_ingestion,
    )

    first_result = kafka_event_processor.process_knowledge_article_event(event)
    second_result = kafka_event_processor.process_knowledge_article_event(
        event)

    assert first_result == "processed"
    assert second_result == "duplicate"
    assert ingestion_calls == 1

    marker_count = db_session.scalar(
        select(func.count(KafkaProcessedEvent.event_id)).where(
            KafkaProcessedEvent.event_id == UUID(event["event_id"]),
        )
    )

    assert marker_count == 1


def test_failed_rag_ingestion_does_not_create_processed_marker(
    db_session,
    data,
    monkeypatch,
):
    TestSession = sessionmaker(
        bind=db_session.get_bind(),
        autoflush=False,
        autocommit=False,
    )

    monkeypatch.setattr(
        kafka_event_processor,
        "SessionLocal",
        TestSession,
    )

    event_id = uuid4()

    event = {
        "schema_version": 1,
        "event_id": str(event_id),
        "tenant_id": data["tenant_a"],
        "event_type": "knowledge_article.created",
        "aggregate_type": "knowledge_article",
        "aggregate_id": str(data["article_a"]),
        "payload": {
            "article_id": data["article_a"],
        },
    }

    def failing_ingestion(
        db,
        tenant_id,
        *,
        commit_transaction=True,
    ):
        raise RuntimeError("Simulated RAG ingestion failure")

    monkeypatch.setattr(
        kafka_event_processor,
        "ingest_knowledge_articles",
        failing_ingestion,
    )

    with pytest.raises(
        RuntimeError,
        match="Simulated RAG ingestion failure",
    ):
        kafka_event_processor.process_knowledge_article_event(event)

    marker = db_session.get(
        KafkaProcessedEvent,
        event_id,
    )

    assert marker is None
