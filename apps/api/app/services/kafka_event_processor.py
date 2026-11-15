
import logging
from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.session import SessionLocal
from app.models.kafka_processed_event import KafkaProcessedEvent
from app.services.rag_ingestion import ingest_knowledge_articles

logger = logging.getLogger(__name__)

SUPPORTED_EVENT_TYPES = {
    "knowledge_article.created",
    "knowledge_article.updated",
    "knowledge_article.unpublished",
    "knowledge_article.deleted",
}


def validate_knowledge_article_event(event: dict) -> dict:
    """Validate and normalize a knowledge article Kafka event."""

    if not isinstance(event, dict):
        raise ValueError("Kafka event must be a JSON object")

    if event.get("schema_version") != 1:
        raise ValueError("Unsupported event schema version")

    try:
        event_id = UUID(str(event["event_id"]))
    except (KeyError, ValueError, TypeError, AttributeError) as exc:
        raise ValueError("Invalid event_id") from exc

    tenant_id = event.get("tenant_id")

    if (
        isinstance(tenant_id, bool)
        or not isinstance(tenant_id, int)
        or tenant_id <= 0
    ):
        raise ValueError("Invalid tenant_id")

    event_type = event.get("event_type")

    if event_type not in SUPPORTED_EVENT_TYPES:
        raise ValueError(f"Unsupported event type: {event_type}")

    if event.get("aggregate_type") != "knowledge_article":
        raise ValueError("Invalid aggregate_type")

    aggregate_id = event.get("aggregate_id")

    if (
        not isinstance(aggregate_id, str)
        or not aggregate_id.isdigit()
        or int(aggregate_id) <= 0
    ):
        raise ValueError("Invalid aggregate_id")

    payload = event.get("payload")

    if not isinstance(payload, dict):
        raise ValueError("Event payload must be an object")

    article_id = payload.get("article_id")

    if (
        isinstance(article_id, bool)
        or not isinstance(article_id, int)
        or article_id <= 0
    ):
        raise ValueError("Invalid payload article_id")

    if article_id != int(aggregate_id):
        raise ValueError(
            "payload article_id does not match aggregate_id"
        )

    return {
        "event_id": event_id,
        "tenant_id": tenant_id,
        "event_type": event_type,
        "aggregate_id": aggregate_id,
    }


def process_knowledge_article_event(event: dict) -> str:
    """
    Process one knowledge article event.

    Returns:
        processed: Event successfully processed.
        duplicate: Event was already processed.
        ignored: Known manual integration-test event.
    """

    # We previously published this test event into the real topic.
    # Ignore that exact test-event format instead of treating it
    # as a failed production event.
    if (
        isinstance(event, dict)
        and event.get("event_type") == "integration.test"
        and event.get("aggregate_type") == "integration_test"
        and isinstance(event.get("payload"), dict)
        and event["payload"].get("test") is True
        and event["payload"].get("source")
        == "manual-kafka-e2e-test"
    ):
        logger.info("Ignoring known manual Kafka integration-test event")
        return "ignored"

    normalized = validate_knowledge_article_event(event)

    db: Session = SessionLocal()

    try:
        existing = db.get(
            KafkaProcessedEvent,
            normalized["event_id"],
        )

        if existing is not None:
            logger.info(
                "Skipping duplicate Kafka event: %s",
                normalized["event_id"],
            )
            return "duplicate"

        # Existing ingestion processes all articles belonging to
        # this tenant. Its PostgreSQL advisory lock serializes
        # concurrent ingestion runs for the same tenant.
        stats = ingest_knowledge_articles(
            db,
            tenant_id=normalized["tenant_id"],
            commit_transaction=False,
        )

        if stats.get("failed", 0) > 0:
            raise RuntimeError(
                "RAG ingestion had partial failures: "
                f"{stats.get('failed')} article(s) failed; "
                f"errors={stats.get('errors', [])}"
            )

        processed_event = KafkaProcessedEvent(
            event_id=normalized["event_id"],
            tenant_id=normalized["tenant_id"],
            event_type=normalized["event_type"],
            aggregate_id=normalized["aggregate_id"],
        )

        db.add(processed_event)
        db.commit()

        logger.info(
            "Kafka event processed: event_id=%s tenant_id=%s "
            "event_type=%s",
            normalized["event_id"],
            normalized["tenant_id"],
            normalized["event_type"],
        )

        return "processed"

    except IntegrityError:
        db.rollback()

        # Another consumer may have completed this exact event
        # concurrently. Check the durable record after rollback.
        existing = db.get(
            KafkaProcessedEvent,
            normalized["event_id"],
        )

        if existing is not None:
            logger.info(
                "Kafka event was processed concurrently: %s",
                normalized["event_id"],
            )
            return "duplicate"

        raise

    except Exception:
        db.rollback()
        logger.exception(
            "Kafka event processing failed: %s",
            normalized["event_id"],
        )
        raise

    finally:
        db.close()
