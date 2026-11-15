
from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import UUID

from sqlalchemy import or_, select, update
from sqlalchemy.orm import Session
from sqlalchemy import func, or_, select, update
from app.models.outbox_event import OutboxEvent


DEFAULT_MAX_ATTEMPTS = 8
DEFAULT_BASE_DELAY_SECONDS = 5
DEFAULT_MAX_DELAY_SECONDS = 900


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _validate_positive_int(value: int, name: str) -> None:
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ValueError(f"{name} must be a positive integer")


def enqueue_outbox_event(
    db: Session,
    *,
    tenant_id: int,
    event_type: str,
    topic: str,
    aggregate_type: str,
    aggregate_id: str,
    payload: dict[str, Any],
) -> OutboxEvent:
    """
    Add an event to the caller's current transaction.

    Does not commit. The caller must commit the business operation
    and outbox event atomically.
    """

    _validate_positive_int(tenant_id, "tenant_id")

    for value, name in (
        (event_type, "event_type"),
        (topic, "topic"),
        (aggregate_type, "aggregate_type"),
        (aggregate_id, "aggregate_id"),
    ):
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{name} must be a non-empty string")

    if not isinstance(payload, dict):
        raise ValueError("payload must be a dictionary")

    event = OutboxEvent(
        tenant_id=tenant_id,
        event_type=event_type.strip(),
        topic=topic.strip(),
        aggregate_type=aggregate_type.strip(),
        aggregate_id=aggregate_id.strip(),
        payload=payload,
        status="pending",
        attempts=0,
    )

    db.add(event)
    db.flush()

    return event


def claim_pending_events(
    db: Session,
    *,
    worker_id: str,
    batch_size: int = 20,
    lease_seconds: int = 60,
    max_attempts: int = DEFAULT_MAX_ATTEMPTS,
    tenant_id: int | None = None,
) -> list[OutboxEvent]:
    """
    Claim available events using PostgreSQL SKIP LOCKED.

    Optional tenant_id supports tenant-scoped claiming, including
    isolated tests. Production publishers can omit tenant_id to
    claim events globally.

    The caller must commit this claim transaction before performing
    network operations such as publishing to Kafka.
    """

    if not isinstance(worker_id, str) or not worker_id.strip():
        raise ValueError("worker_id must be a non-empty string")

    _validate_positive_int(batch_size, "batch_size")
    _validate_positive_int(lease_seconds, "lease_seconds")
    _validate_positive_int(max_attempts, "max_attempts")

    if tenant_id is not None:
        _validate_positive_int(tenant_id, "tenant_id")

    now = _utc_now()

    available_condition = or_(
        (
            (OutboxEvent.status == "pending")
            & (OutboxEvent.available_at <= func.clock_timestamp())
        ),
        (
            (OutboxEvent.status == "processing")
            & (OutboxEvent.locked_until.is_not(None))
            & (OutboxEvent.locked_until <= now)
        ),
    )

    if tenant_id is not None:
        available_condition = (
            available_condition
            & (OutboxEvent.tenant_id == tenant_id)
        )

    # Move exhausted events to dead instead of leaving them stuck.
    db.execute(
        update(OutboxEvent)
        .where(
            available_condition,
            OutboxEvent.attempts >= max_attempts,
        )
        .values(
            status="dead",
            locked_until=None,
            locked_by=None,
            last_error="Maximum publication attempts exhausted",
            updated_at=now,
        )
    )

    statement = (
        select(OutboxEvent)
        .where(
            available_condition,
            OutboxEvent.attempts < max_attempts,
        )
        .order_by(
            OutboxEvent.available_at.asc(),
            OutboxEvent.created_at.asc(),
            OutboxEvent.id.asc(),
        )
        .limit(batch_size)
        .with_for_update(skip_locked=True)
    )

    events = list(db.scalars(statement).all())

    for event in events:
        event.status = "processing"
        event.attempts += 1
        event.locked_by = worker_id.strip()
        event.locked_until = now + timedelta(seconds=lease_seconds)
        event.updated_at = now

    db.flush()

    return events


def _get_owned_processing_event(
    db: Session,
    *,
    event_id: UUID,
    worker_id: str,
) -> OutboxEvent:
    if not isinstance(event_id, UUID):
        raise ValueError("event_id must be a UUID")

    if not isinstance(worker_id, str) or not worker_id.strip():
        raise ValueError("worker_id must be a non-empty string")

    event = db.scalar(
        select(OutboxEvent)
        .where(
            OutboxEvent.event_id == event_id,
            OutboxEvent.status == "processing",
            OutboxEvent.locked_by == worker_id.strip(),
        )
        .with_for_update()
    )

    if event is None:
        raise ValueError(
            "Event is not processing or is owned by another worker"
        )

    if event.locked_until is None or event.locked_until <= _utc_now():
        raise ValueError("Event processing lease has expired")

    return event


def mark_event_published(
    db: Session,
    *,
    event_id: UUID,
    worker_id: str,
) -> OutboxEvent:
    """Mark an event as successfully published to Kafka."""

    event = _get_owned_processing_event(
        db,
        event_id=event_id,
        worker_id=worker_id,
    )

    now = _utc_now()

    event.status = "published"
    event.published_at = now
    event.locked_until = None
    event.locked_by = None
    event.last_error = None
    event.updated_at = now

    db.flush()

    return event


def schedule_event_retry(
    db: Session,
    *,
    event_id: UUID,
    worker_id: str,
    error: str,
    max_attempts: int = DEFAULT_MAX_ATTEMPTS,
    base_delay_seconds: int = DEFAULT_BASE_DELAY_SECONDS,
    max_delay_seconds: int = DEFAULT_MAX_DELAY_SECONDS,
) -> OutboxEvent:
    """
    Schedule an exponential-backoff retry.

    Once max_attempts is reached, the event moves to dead.
    """

    _validate_positive_int(max_attempts, "max_attempts")
    _validate_positive_int(base_delay_seconds, "base_delay_seconds")
    _validate_positive_int(max_delay_seconds, "max_delay_seconds")

    if max_delay_seconds < base_delay_seconds:
        raise ValueError(
            "max_delay_seconds must be greater than or equal to "
            "base_delay_seconds"
        )

    if not isinstance(error, str) or not error.strip():
        raise ValueError("error must be a non-empty string")

    event = _get_owned_processing_event(
        db,
        event_id=event_id,
        worker_id=worker_id,
    )

    now = _utc_now()

    event.last_error = error.strip()[:4000]
    event.locked_until = None
    event.locked_by = None
    event.updated_at = now

    if event.attempts >= max_attempts:
        event.status = "dead"
    else:
        max_exponent = max(
            0,
            (max_delay_seconds // base_delay_seconds).bit_length(),
        )

        exponent = min(
            max(event.attempts - 1, 0),
            max_exponent,
        )

        delay = min(
            base_delay_seconds * (2 ** exponent),
            max_delay_seconds,
        )

        event.status = "pending"
        event.available_at = now + timedelta(seconds=delay)

    db.flush()

    return event


def mark_event_dead(
    db: Session,
    *,
    event_id: UUID,
    worker_id: str,
    error: str,
) -> OutboxEvent:
    """Explicitly move a processing event to the dead state."""

    if not isinstance(error, str) or not error.strip():
        raise ValueError("error must be a non-empty string")

    event = _get_owned_processing_event(
        db,
        event_id=event_id,
        worker_id=worker_id,
    )

    now = _utc_now()

    event.status = "dead"
    event.last_error = error.strip()[:4000]
    event.locked_until = None
    event.locked_by = None
    event.updated_at = now

    db.flush()

    return event
