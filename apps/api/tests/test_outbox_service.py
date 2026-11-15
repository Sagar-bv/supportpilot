
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from threading import Event
from uuid import UUID

import pytest
from sqlalchemy import create_engine, select, update
from sqlalchemy.orm import sessionmaker

from app.models.outbox_event import OutboxEvent
from app.services.outbox_service import (
    claim_pending_events,
    enqueue_outbox_event,
    mark_event_dead,
    mark_event_published,
    schedule_event_retry,
)


def _enqueue(db, tenant_id):
    return enqueue_outbox_event(
        db,
        tenant_id=tenant_id,
        event_type="knowledge_article.created",
        topic="knowledge.article.events",
        aggregate_type="knowledge_article",
        aggregate_id="article-100",
        payload={"article_id": 100},
    )


def test_enqueue_outbox_event(db_session, data):
    event = _enqueue(db_session, data["tenant_a"])

    assert event.id is not None
    assert isinstance(event.event_id, UUID)
    assert event.status == "pending"
    assert event.attempts == 0
    assert event.payload == {"article_id": 100}

    db_session.commit()


def test_claim_pending_events(db_session, data):
    _enqueue(db_session, data["tenant_a"])
    db_session.commit()

    events = claim_pending_events(
        db_session,
        worker_id="publisher-test-1",
        batch_size=10,
        tenant_id=data["tenant_a"],
    )

    assert len(events) == 1
    assert events[0].status == "processing"
    assert events[0].locked_by == "publisher-test-1"
    assert events[0].attempts == 1
    assert events[0].locked_until is not None

    db_session.commit()


def test_mark_event_published(db_session, data):
    event = _enqueue(db_session, data["tenant_a"])
    db_session.commit()

    claimed = claim_pending_events(
        db_session,
        worker_id="publisher-test-2",
        tenant_id=data["tenant_a"],
    )
    db_session.commit()

    assert len(claimed) == 1
    assert claimed[0].event_id == event.event_id

    result = mark_event_published(
        db_session,
        event_id=claimed[0].event_id,
        worker_id="publisher-test-2",
    )

    assert result.status == "published"
    assert result.published_at is not None
    assert result.locked_by is None
    assert result.locked_until is None

    db_session.commit()


def test_schedule_event_retry(db_session, data):
    event = _enqueue(db_session, data["tenant_a"])
    db_session.commit()

    claimed = claim_pending_events(
        db_session,
        worker_id="publisher-test-3",
        tenant_id=data["tenant_a"],
    )
    db_session.commit()

    assert len(claimed) == 1
    assert claimed[0].event_id == event.event_id

    result = schedule_event_retry(
        db_session,
        event_id=claimed[0].event_id,
        worker_id="publisher-test-3",
        error="Temporary Kafka connection failure",
    )

    assert result.status == "pending"
    assert result.available_at is not None
    assert result.last_error == "Temporary Kafka connection failure"
    assert result.locked_by is None

    db_session.commit()


def test_mark_event_dead(db_session, data):
    event = _enqueue(db_session, data["tenant_a"])
    db_session.commit()

    claimed = claim_pending_events(
        db_session,
        worker_id="publisher-test-4",
        tenant_id=data["tenant_a"],
    )
    db_session.commit()

    assert len(claimed) == 1
    assert claimed[0].event_id == event.event_id

    result = mark_event_dead(
        db_session,
        event_id=claimed[0].event_id,
        worker_id="publisher-test-4",
        error="Invalid event payload",
    )

    assert result.status == "dead"
    assert result.last_error == "Invalid event payload"
    assert result.locked_by is None

    db_session.commit()


def test_cannot_publish_event_owned_by_another_worker(db_session, data):
    event = _enqueue(db_session, data["tenant_a"])
    db_session.commit()

    claimed = claim_pending_events(
        db_session,
        worker_id="publisher-owner",
        tenant_id=data["tenant_a"],
    )
    db_session.commit()

    assert len(claimed) == 1
    assert claimed[0].event_id == event.event_id

    with pytest.raises(ValueError, match="owned by another worker"):
        mark_event_published(
            db_session,
            event_id=claimed[0].event_id,
            worker_id="different-worker",
        )


def test_enqueue_rejects_invalid_tenant_id(db_session):
    with pytest.raises(ValueError):
        enqueue_outbox_event(
            db_session,
            tenant_id=True,
            event_type="knowledge_article.created",
            topic="knowledge.article.events",
            aggregate_type="knowledge_article",
            aggregate_id="article-100",
            payload={"article_id": 100},
        )


def test_concurrent_publishers_claim_different_events(
    test_database_url,
    data,
):
    engine = create_engine(test_database_url, pool_pre_ping=True)

    TestSession = sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
    )

    tenant_id = data["tenant_a"]

    setup_session = TestSession()

    try:
        first_event = enqueue_outbox_event(
            setup_session,
            tenant_id=tenant_id,
            event_type="knowledge_article.created",
            topic="knowledge.article.events",
            aggregate_type="knowledge_article",
            aggregate_id="concurrent-article-1",
            payload={"article_id": 1001},
        )

        second_event = enqueue_outbox_event(
            setup_session,
            tenant_id=tenant_id,
            event_type="knowledge_article.updated",
            topic="knowledge.article.events",
            aggregate_type="knowledge_article",
            aggregate_id="concurrent-article-2",
            payload={"article_id": 1002},
        )

        expected_ids = {
            first_event.event_id,
            second_event.event_id,
        }

        setup_session.commit()

    finally:
        setup_session.close()

    first_claimed = Event()
    release_first = Event()

    def first_publisher():
        session = TestSession()

        try:
            events = claim_pending_events(
                session,
                worker_id="concurrent-publisher-1",
                batch_size=1,
                tenant_id=tenant_id,
            )

            assert len(events) == 1

            claimed_id = events[0].event_id

            # Keep the first transaction open while holding its row lock.
            first_claimed.set()

            if not release_first.wait(timeout=10):
                raise TimeoutError("Second publisher did not finish")

            session.commit()

            return claimed_id

        finally:
            session.close()

    def second_publisher():
        session = TestSession()

        try:
            events = claim_pending_events(
                session,
                worker_id="concurrent-publisher-2",
                batch_size=1,
                tenant_id=tenant_id,
            )

            session.commit()

            return [event.event_id for event in events]

        finally:
            session.close()

    try:
        with ThreadPoolExecutor(max_workers=2) as executor:
            first_future = executor.submit(first_publisher)

            assert first_claimed.wait(timeout=10), (
                "First publisher did not claim an event"
            )

            second_future = executor.submit(second_publisher)

            second_ids = second_future.result(timeout=10)

            release_first.set()

            first_id = first_future.result(timeout=10)

        assert len(second_ids) == 1
        assert first_id in expected_ids
        assert second_ids[0] in expected_ids
        assert first_id != second_ids[0]

    finally:
        release_first.set()

        cleanup_session = TestSession()

        try:
            cleanup_session.execute(
                OutboxEvent.__table__.delete().where(
                    OutboxEvent.event_id.in_(expected_ids)
                )
            )
            cleanup_session.commit()
        finally:
            cleanup_session.close()
            engine.dispose()


def test_expired_lease_can_be_reclaimed(db_session, data):
    event = _enqueue(db_session, data["tenant_a"])
    db_session.commit()

    first_claim = claim_pending_events(
        db_session,
        worker_id="lease-worker-1",
        lease_seconds=60,
        tenant_id=data["tenant_a"],
    )
    db_session.commit()

    assert len(first_claim) == 1
    assert first_claim[0].event_id == event.event_id

    db_session.execute(
        update(OutboxEvent)
        .where(OutboxEvent.event_id == event.event_id)
        .values(
            locked_until=datetime.now(timezone.utc) - timedelta(seconds=5)
        )
    )
    db_session.commit()

    second_claim = claim_pending_events(
        db_session,
        worker_id="lease-worker-2",
        tenant_id=data["tenant_a"],
    )

    assert len(second_claim) == 1
    assert second_claim[0].event_id == event.event_id
    assert second_claim[0].locked_by == "lease-worker-2"
    assert second_claim[0].attempts == 2

    db_session.commit()


def test_expired_worker_cannot_publish(db_session, data):
    event = _enqueue(db_session, data["tenant_a"])
    db_session.commit()

    claimed = claim_pending_events(
        db_session,
        worker_id="expired-worker",
        tenant_id=data["tenant_a"],
    )
    db_session.commit()

    assert len(claimed) == 1
    assert claimed[0].event_id == event.event_id

    db_session.execute(
        update(OutboxEvent)
        .where(OutboxEvent.event_id == event.event_id)
        .values(
            locked_until=datetime.now(timezone.utc) - timedelta(seconds=5)
        )
    )
    db_session.commit()

    with pytest.raises(ValueError, match="lease has expired"):
        mark_event_published(
            db_session,
            event_id=claimed[0].event_id,
            worker_id="expired-worker",
        )


def test_retry_moves_event_to_dead_at_max_attempts(db_session, data):
    event = _enqueue(db_session, data["tenant_a"])
    db_session.commit()

    claimed = claim_pending_events(
        db_session,
        worker_id="retry-limit-worker",
        max_attempts=1,
        tenant_id=data["tenant_a"],
    )
    db_session.commit()

    assert len(claimed) == 1
    assert claimed[0].event_id == event.event_id
    assert claimed[0].attempts == 1

    result = schedule_event_retry(
        db_session,
        event_id=claimed[0].event_id,
        worker_id="retry-limit-worker",
        error="Kafka unavailable",
        max_attempts=1,
    )

    assert result.status == "dead"
    assert result.last_error == "Kafka unavailable"
    assert result.locked_by is None
    assert result.locked_until is None

    db_session.commit()


def test_claim_does_not_return_event_with_active_lease(db_session, data):
    event = _enqueue(db_session, data["tenant_a"])
    db_session.commit()

    first_claim = claim_pending_events(
        db_session,
        worker_id="active-lease-worker",
        lease_seconds=300,
        tenant_id=data["tenant_a"],
    )
    db_session.commit()

    assert len(first_claim) == 1
    assert first_claim[0].event_id == event.event_id

    second_claim = claim_pending_events(
        db_session,
        worker_id="another-worker",
        tenant_id=data["tenant_a"],
    )

    assert second_claim == []

    db_session.commit()
