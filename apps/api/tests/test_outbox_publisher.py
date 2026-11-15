
from datetime import datetime, timezone
from types import SimpleNamespace
from uuid import uuid4
from unittest.mock import MagicMock

import pytest

from app.workers import outbox_publisher


def make_event(
    *,
    topic="knowledge.article.events",
    event_type="knowledge_article.created",
    aggregate_id="article-100",
):
    return SimpleNamespace(
        event_id=uuid4(),
        tenant_id=101,
        event_type=event_type,
        topic=topic,
        aggregate_type="knowledge_article",
        aggregate_id=aggregate_id,
        payload={"article_id": 100},
        created_at=datetime.now(timezone.utc),
    )


def make_fake_session():
    session = MagicMock()
    return session


def make_producer():
    producer = MagicMock()
    return producer


def test_successful_delivery_marks_event_published(monkeypatch):
    event = make_event()
    session = make_fake_session()
    producer = make_producer()

    monkeypatch.setattr(
        outbox_publisher,
        "SessionLocal",
        lambda: session,
    )

    monkeypatch.setattr(
        outbox_publisher,
        "mark_event_published",
        MagicMock(),
    )

    event_data = {
        "event_id": event.event_id,
        "topic": event.topic,
        "aggregate_type": event.aggregate_type,
        "aggregate_id": event.aggregate_id,
        "message": outbox_publisher._event_to_message(event),
    }

    outbox_publisher.publish_claimed_event(
        producer,
        event_data,
    )

    producer.publish.assert_called_once_with(
        topic="knowledge.article.events",
        key="knowledge_article:article-100",
        event=event_data["message"],
    )

    outbox_publisher.mark_event_published.assert_called_once_with(
        session,
        event_id=event.event_id,
        worker_id=outbox_publisher.WORKER_ID,
    )

    session.commit.assert_called_once()
    session.close.assert_called_once()


def test_delivery_failure_schedules_retry(monkeypatch):
    event = make_event()
    session = make_fake_session()
    producer = make_producer()

    producer.publish.side_effect = RuntimeError(
        "Kafka broker unavailable"
    )

    retry_mock = MagicMock()

    monkeypatch.setattr(
        outbox_publisher,
        "SessionLocal",
        lambda: session,
    )

    monkeypatch.setattr(
        outbox_publisher,
        "schedule_event_retry",
        retry_mock,
    )

    event_data = {
        "event_id": event.event_id,
        "topic": event.topic,
        "aggregate_type": event.aggregate_type,
        "aggregate_id": event.aggregate_id,
        "message": outbox_publisher._event_to_message(event),
    }

    outbox_publisher.publish_claimed_event(
        producer,
        event_data,
    )

    retry_mock.assert_called_once_with(
        session,
        event_id=event.event_id,
        worker_id=outbox_publisher.WORKER_ID,
        error="Kafka broker unavailable",
        max_attempts=outbox_publisher.MAX_ATTEMPTS,
    )

    session.commit.assert_called_once()
    session.close.assert_called_once()

    outbox_publisher.mark_event_published = getattr(
        outbox_publisher,
        "mark_event_published",
    )


def test_event_is_not_marked_published_before_kafka_acknowledgement(
    monkeypatch,
):
    event = make_event()
    session = make_fake_session()
    producer = make_producer()

    operations = []

    def publish(**kwargs):
        operations.append("kafka_publish")

    def mark_published(*args, **kwargs):
        operations.append("database_published")

    producer.publish.side_effect = publish

    monkeypatch.setattr(
        outbox_publisher,
        "SessionLocal",
        lambda: session,
    )

    monkeypatch.setattr(
        outbox_publisher,
        "mark_event_published",
        mark_published,
    )

    event_data = {
        "event_id": event.event_id,
        "topic": event.topic,
        "aggregate_type": event.aggregate_type,
        "aggregate_id": event.aggregate_id,
        "message": outbox_publisher._event_to_message(event),
    }

    outbox_publisher.publish_claimed_event(
        producer,
        event_data,
    )

    assert operations == [
        "kafka_publish",
        "database_published",
    ]


def test_run_once_processes_multiple_events(monkeypatch):
    first_event = make_event(
        aggregate_id="article-101",
    )

    second_event = make_event(
        event_type="knowledge_article.updated",
        aggregate_id="article-102",
    )

    session = make_fake_session()
    producer = make_producer()

    claimed_events = [first_event, second_event]

    monkeypatch.setattr(
        outbox_publisher,
        "SessionLocal",
        lambda: session,
    )

    monkeypatch.setattr(
        outbox_publisher,
        "claim_pending_events",
        MagicMock(return_value=claimed_events),
    )

    published_events = []

    def fake_publish_claimed_event(producer_arg, event_data):
        published_events.append(event_data)

    monkeypatch.setattr(
        outbox_publisher,
        "publish_claimed_event",
        fake_publish_claimed_event,
    )

    processed = outbox_publisher.run_once(producer)

    assert processed == 2
    assert len(published_events) == 2

    assert published_events[0]["event_id"] == first_event.event_id
    assert published_events[1]["event_id"] == second_event.event_id

    outbox_publisher.claim_pending_events.assert_called_once_with(
        session,
        worker_id=outbox_publisher.WORKER_ID,
        batch_size=outbox_publisher.BATCH_SIZE,
        lease_seconds=outbox_publisher.LEASE_SECONDS,
        max_attempts=outbox_publisher.MAX_ATTEMPTS,
    )

    session.commit.assert_called_once()
    session.close.assert_called_once()


def test_run_once_returns_zero_when_no_events_exist(monkeypatch):
    session = make_fake_session()
    producer = make_producer()

    monkeypatch.setattr(
        outbox_publisher,
        "SessionLocal",
        lambda: session,
    )

    monkeypatch.setattr(
        outbox_publisher,
        "claim_pending_events",
        MagicMock(return_value=[]),
    )

    publish_mock = MagicMock()

    monkeypatch.setattr(
        outbox_publisher,
        "publish_claimed_event",
        publish_mock,
    )

    processed = outbox_publisher.run_once(producer)

    assert processed == 0
    publish_mock.assert_not_called()

    session.commit.assert_called_once()
    session.close.assert_called_once()


def test_run_once_rolls_back_when_claim_fails(monkeypatch):
    session = make_fake_session()
    producer = make_producer()

    monkeypatch.setattr(
        outbox_publisher,
        "SessionLocal",
        lambda: session,
    )

    monkeypatch.setattr(
        outbox_publisher,
        "claim_pending_events",
        MagicMock(
            side_effect=RuntimeError("Database unavailable")
        ),
    )

    publish_mock = MagicMock()

    monkeypatch.setattr(
        outbox_publisher,
        "publish_claimed_event",
        publish_mock,
    )

    processed = outbox_publisher.run_once(producer)

    assert processed == 0

    session.rollback.assert_called_once()
    session.close.assert_called_once()
    publish_mock.assert_not_called()


def test_lease_covers_sequential_publish_timeout():
    lease = outbox_publisher._calculate_lease_seconds(
        batch_size=10,
        publish_timeout_seconds=15,
        configured_lease_seconds=120,
        safety_margin_seconds=30,
    )

    assert lease == 180


def test_lease_preserves_larger_configured_value():
    lease = outbox_publisher._calculate_lease_seconds(
        batch_size=10,
        publish_timeout_seconds=15,
        configured_lease_seconds=240,
        safety_margin_seconds=30,
    )

    assert lease == 240
