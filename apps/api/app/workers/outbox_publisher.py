
import logging
import os
import socket
import time
import math
from typing import Any

from app.db.session import SessionLocal
from app.services.kafka_producer import KafkaEventProducer
from app.services.outbox_service import (
    claim_pending_events,
    mark_event_published,
    schedule_event_retry,
)

logger = logging.getLogger("supportpilot.outbox_publisher")

BATCH_SIZE = int(os.getenv("OUTBOX_BATCH_SIZE", "10"))

POLL_INTERVAL = float(
    os.getenv("OUTBOX_POLL_INTERVAL_SECONDS", "2")
)

PUBLISH_TIMEOUT_SECONDS = float(
    os.getenv("KAFKA_PUBLISH_TIMEOUT_SECONDS", "15")
)

LEASE_SAFETY_MARGIN_SECONDS = float(
    os.getenv("OUTBOX_LEASE_SAFETY_MARGIN_SECONDS", "30")
)


def _calculate_lease_seconds(
    batch_size: int,
    publish_timeout_seconds: float,
    configured_lease_seconds: int,
    safety_margin_seconds: float = 30,
) -> int:
    """Ensure a batch lease covers sequential Kafka publications."""

    if batch_size <= 0:
        raise ValueError("Batch size must be positive")

    if publish_timeout_seconds <= 0:
        raise ValueError("Publish timeout must be positive")

    if configured_lease_seconds <= 0:
        raise ValueError("Configured lease must be positive")

    if safety_margin_seconds < 0:
        raise ValueError("Lease safety margin cannot be negative")

    required_lease = math.ceil(
        batch_size * publish_timeout_seconds
        + safety_margin_seconds
    )

    return max(configured_lease_seconds, required_lease)


LEASE_SECONDS = _calculate_lease_seconds(
    batch_size=BATCH_SIZE,
    publish_timeout_seconds=PUBLISH_TIMEOUT_SECONDS,
    configured_lease_seconds=int(
        os.getenv("OUTBOX_LEASE_SECONDS", "120")
    ),
    safety_margin_seconds=LEASE_SAFETY_MARGIN_SECONDS,
)

MAX_ATTEMPTS = int(os.getenv("OUTBOX_MAX_ATTEMPTS", "8"))

WORKER_ID = (
    f"supportpilot-publisher-{socket.gethostname()}-{os.getpid()}"
)


def _event_to_message(event: Any) -> dict[str, Any]:
    """Build a JSON-serializable event envelope."""

    return {
        "schema_version": 1,
        "event_id": str(event.event_id),
        "tenant_id": event.tenant_id,
        "event_type": event.event_type,
        "aggregate_type": event.aggregate_type,
        "aggregate_id": event.aggregate_id,
        "payload": event.payload,
        "created_at": (
            event.created_at.isoformat()
            if event.created_at
            else None
        ),
    }


def publish_claimed_event(
    producer: KafkaEventProducer,
    event_data: dict[str, Any],
) -> None:
    """Publish one event and update its database state."""

    try:
        producer.publish(
            topic=event_data["topic"],
            key=(
                f'{event_data["aggregate_type"]}:'
                f'{event_data["aggregate_id"]}'
            ),
            event=event_data["message"],
        )

    except Exception as exc:
        logger.exception(
            "Failed to publish outbox event %s",
            event_data["event_id"],
        )

        retry_session = SessionLocal()

        try:
            schedule_event_retry(
                retry_session,
                event_id=event_data["event_id"],
                worker_id=WORKER_ID,
                error=str(exc),
                max_attempts=MAX_ATTEMPTS,
            )
            retry_session.commit()

            logger.warning(
                "Scheduled retry for event %s",
                event_data["event_id"],
            )

        except Exception:
            retry_session.rollback()
            logger.exception(
                "Could not schedule retry for event %s",
                event_data["event_id"],
            )

        finally:
            retry_session.close()

        return

    publish_session = SessionLocal()

    try:
        mark_event_published(
            publish_session,
            event_id=event_data["event_id"],
            worker_id=WORKER_ID,
        )
        publish_session.commit()

        logger.info(
            "Outbox event marked published: %s",
            event_data["event_id"],
        )

    except Exception:
        publish_session.rollback()

        logger.exception(
            "Kafka accepted event %s, but its database status "
            "could not be updated. It may be published again.",
            event_data["event_id"],
        )

    finally:
        publish_session.close()


def run_once(producer: KafkaEventProducer) -> int:
    """Claim and publish one batch of available events."""

    session = SessionLocal()

    try:
        events = claim_pending_events(
            session,
            worker_id=WORKER_ID,
            batch_size=BATCH_SIZE,
            lease_seconds=LEASE_SECONDS,
            max_attempts=MAX_ATTEMPTS,
        )

        # Persist ownership before making Kafka network calls.
        session.commit()

        event_data = [
            {
                "event_id": event.event_id,
                "topic": event.topic,
                "aggregate_type": event.aggregate_type,
                "aggregate_id": event.aggregate_id,
                "message": _event_to_message(event),
            }
            for event in events
        ]

    except Exception:
        session.rollback()
        logger.exception("Could not claim outbox events")
        return 0

    finally:
        session.close()

    for item in event_data:
        publish_claimed_event(producer, item)

    return len(event_data)


def run_forever() -> None:
    """Run the independent outbox publisher."""

    logging.basicConfig(
        level=os.getenv("LOG_LEVEL", "INFO"),
        format=(
            "%(asctime)s %(levelname)s "
            "%(name)s %(message)s"
        ),
    )

    producer = KafkaEventProducer()

    logger.info(
        "Outbox publisher started: worker=%s bootstrap=%s",
        WORKER_ID,
        producer.bootstrap_servers,
    )

    try:
        while True:
            processed = run_once(producer)

            if processed == 0:
                time.sleep(POLL_INTERVAL)

    except KeyboardInterrupt:
        logger.info("Outbox publisher shutdown requested")

    finally:
        producer.close()
        logger.info("Outbox publisher stopped")


if __name__ == "__main__":
    run_forever()
