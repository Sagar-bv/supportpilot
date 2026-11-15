import base64
import json
import logging
import os
import time
from datetime import datetime, timezone

from confluent_kafka import Consumer, KafkaError
import signal
import threading
from app.services.kafka_event_processor import (
    process_knowledge_article_event,
    validate_knowledge_article_event,
)
from app.services.kafka_producer import KafkaEventProducer


logger = logging.getLogger(__name__)

KAFKA_BOOTSTRAP_SERVERS = os.getenv(
    "KAFKA_BOOTSTRAP_SERVERS",
    "localhost:9092",
)

KAFKA_TOPIC = os.getenv(
    "KAFKA_CONSUMER_TOPIC",
    "knowledge.article.events",
)

KAFKA_DLQ_TOPIC = os.getenv(
    "KAFKA_DLQ_TOPIC",
    "knowledge.article.events.dlq",
)

KAFKA_GROUP_ID = os.getenv(
    "KAFKA_CONSUMER_GROUP_ID",
    "supportpilot-rag-consumer",
)

POLL_TIMEOUT_SECONDS = float(
    os.getenv("KAFKA_POLL_TIMEOUT_SECONDS", "1")
)

MAX_PROCESSING_RETRIES = int(
    os.getenv("KAFKA_MAX_PROCESSING_RETRIES", "3")
)

RETRY_BASE_DELAY_SECONDS = float(
    os.getenv("KAFKA_RETRY_BASE_DELAY_SECONDS", "2")
)

RETRY_MAX_DELAY_SECONDS = float(
    os.getenv("KAFKA_RETRY_MAX_DELAY_SECONDS", "30")
)


class KafkaEventConsumer:
    """Consumes knowledge article events and triggers RAG ingestion."""

    def __init__(self) -> None:
        self.consumer = Consumer(
            {
                "bootstrap.servers": KAFKA_BOOTSTRAP_SERVERS,
                "group.id": KAFKA_GROUP_ID,
                "client.id": "supportpilot-rag-consumer",
                "enable.auto.commit": False,
                "enable.auto.offset.store": False,
                "auto.offset.reset": "earliest",
                "session.timeout.ms": 45000,
                # RAG ingestion can take time.
                "max.poll.interval.ms": 1800000,
            }
        )

        self.dlq_producer = KafkaEventProducer()
        self._stop_event = threading.Event()

    def _send_to_dead_letter(
        self,
        message,
        *,
        reason: str,
    ) -> None:
        """Publish an invalid event to the DLQ before committing its offset."""

        raw_value = message.value() or b""
        raw_key = message.key() or b""

        envelope = {
            "source_topic": message.topic(),
            "source_partition": message.partition(),
            "source_offset": message.offset(),
            "source_timestamp": message.timestamp()[1],
            "failure_reason": reason,
            "failed_at": datetime.now(timezone.utc).isoformat(),
            "raw_key_base64": base64.b64encode(raw_key).decode("ascii"),
            "raw_value_base64": base64.b64encode(raw_value).decode("ascii"),
        }

        dlq_key = (
            f"{message.topic()}:"
            f"{message.partition()}:"
            f"{message.offset()}"
        )

        self.dlq_producer.publish(
            topic=KAFKA_DLQ_TOPIC,
            key=dlq_key,
            event=envelope,
        )

        logger.error(
            "Invalid Kafka event sent to DLQ: "
            "topic=%s partition=%s offset=%s reason=%s",
            message.topic(),
            message.partition(),
            message.offset(),
            reason,
        )

    def _commit_message(self, message) -> None:
        """Commit an offset synchronously after successful processing."""

        self.consumer.commit(
            message=message,
            asynchronous=False,
        )

        logger.info(
            "Kafka offset committed: topic=%s partition=%s offset=%s",
            message.topic(),
            message.partition(),
            message.offset(),
        )

    def process_message(self, message) -> str:
        """Process one Kafka message and commit only after durable handling."""

        raw_value = message.value()

        if raw_value is None:
            self._send_to_dead_letter(
                message,
                reason="Kafka message has an empty value",
            )
            self._commit_message(message)
            return "dead_lettered"

        # Invalid UTF-8 or JSON is permanently invalid.
        try:
            decoded_value = raw_value.decode("utf-8")
            event = json.loads(decoded_value)
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            self._send_to_dead_letter(
                message,
                reason=f"Invalid JSON message: {exc}",
            )
            self._commit_message(message)
            return "dead_lettered"

        # Validate before processing so malformed events go to the DLQ.
        # Unexpected errors during actual processing remain retryable.
        try:
            validate_knowledge_article_event(event)
        except ValueError as exc:
            # The processor intentionally ignores the one known manual
            # integration-test event already published to this topic.
            is_known_test_event = (
                isinstance(event, dict)
                and event.get("event_type") == "integration.test"
                and event.get("aggregate_type") == "integration_test"
                and isinstance(event.get("payload"), dict)
                and event["payload"].get("test") is True
                and event["payload"].get("source")
                == "manual-kafka-e2e-test"
            )

            if not is_known_test_event:
                self._send_to_dead_letter(
                    message,
                    reason=str(exc),
                )
                self._commit_message(message)
                return "dead_lettered"

        # Database errors, embedding errors, and other processing failures
        # propagate. The offset remains uncommitted.
        result = process_knowledge_article_event(event)

        if result not in {"processed", "duplicate", "ignored"}:
            raise RuntimeError(
                f"Unexpected Kafka processor result: {result}"
            )

        self._commit_message(message)

        logger.info(
            "Kafka event handled: result=%s topic=%s partition=%s offset=%s",
            result,
            message.topic(),
            message.partition(),
            message.offset(),
        )

        return result

    def process_message_with_retries(self, message) -> str:
        """Retry transient message-processing failures with bounded backoff."""

        for attempt in range(MAX_PROCESSING_RETRIES + 1):
            try:
                return self.process_message(message)

            except Exception:
                if attempt >= MAX_PROCESSING_RETRIES:
                    logger.exception(
                        "Kafka message failed after %s retries: "
                        "topic=%s partition=%s offset=%s",
                        MAX_PROCESSING_RETRIES,
                        message.topic(),
                        message.partition(),
                        message.offset(),
                    )
                    raise

                delay = min(
                    RETRY_BASE_DELAY_SECONDS * (2 ** attempt),
                    RETRY_MAX_DELAY_SECONDS,
                )

                logger.exception(
                    "Kafka message processing failed; retrying "
                    "in %.1f seconds (retry %s/%s): "
                    "topic=%s partition=%s offset=%s",
                    delay,
                    attempt + 1,
                    MAX_PROCESSING_RETRIES,
                    message.topic(),
                    message.partition(),
                    message.offset(),
                )

                # Interrupt backoff if graceful shutdown is requested.
                if self._stop_event.wait(delay):
                    raise RuntimeError(
                        "Kafka consumer shutdown interrupted message retry"
                    )

    def run_forever(self) -> None:
        logger.info(
            "Starting Kafka consumer: topic=%s group=%s",
            KAFKA_TOPIC,
            KAFKA_GROUP_ID,
        )

        self.consumer.subscribe([KAFKA_TOPIC])

        try:
            while not self._stop_event.is_set():
                message = self.consumer.poll(POLL_TIMEOUT_SECONDS)

                if message is None:
                    continue

                if message.error():
                    if message.error().code() == KafkaError._PARTITION_EOF:
                        continue

                    raise RuntimeError(
                        f"Kafka consumer error: {message.error()}"
                    )

                self.process_message_with_retries(message)

        finally:
            logger.info("Closing Kafka consumer")

            try:
                self.consumer.close()
            finally:
                self.dlq_producer.close()

            logger.info("Kafka consumer shutdown complete")

    def request_shutdown(self, signum=None, frame=None) -> None:
        """Request the consumer polling loop to stop."""
        logger.info(
            "Kafka consumer shutdown requested: signal=%s",
            signum,
        )
        self._stop_event.set()


def main() -> None:
    logging.basicConfig(
        level=os.getenv("LOG_LEVEL", "INFO").upper(),
        format=(
            "%(asctime)s %(levelname)s "
            "%(name)s - %(message)s"
        ),
    )

    consumer = KafkaEventConsumer()

    signal.signal(
        signal.SIGINT,
        consumer.request_shutdown,
    )

    signal.signal(
        signal.SIGTERM,
        consumer.request_shutdown,
    )

    try:
        consumer.run_forever()
    except KeyboardInterrupt:
        consumer.request_shutdown()
    except Exception:
        logger.exception(
            "Kafka consumer stopped because of an unrecoverable error"
        )
        raise


if __name__ == "__main__":
    main()
