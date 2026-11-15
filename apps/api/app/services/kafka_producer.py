
import json
import logging
import os
from typing import Any

from confluent_kafka import Producer

logger = logging.getLogger(__name__)


class KafkaEventProducer:
    """Small synchronous wrapper around the Confluent Kafka producer."""

    def __init__(self) -> None:
        self.bootstrap_servers = os.getenv(
            "KAFKA_BOOTSTRAP_SERVERS",
            "localhost:9092",
        )

        self.timeout_seconds = float(
            os.getenv("KAFKA_PUBLISH_TIMEOUT_SECONDS", "15")
        )

        self.producer = Producer(
            {
                "bootstrap.servers": self.bootstrap_servers,
                "client.id": os.getenv(
                    "KAFKA_CLIENT_ID",
                    "supportpilot-api",
                ),
                "enable.idempotence": True,
                "acks": "all",
                "retries": 10,
                "max.in.flight.requests.per.connection": 5,
                "message.timeout.ms": int(
                    self.timeout_seconds * 1000
                ),
            }
        )

    @staticmethod
    def serialize_event(event: dict[str, Any]) -> bytes:
        return json.dumps(
            event,
            ensure_ascii=False,
            separators=(",", ":"),
        ).encode("utf-8")

    def publish(
        self,
        *,
        topic: str,
        key: str,
        event: dict[str, Any],
    ) -> None:
        if not topic or not topic.strip():
            raise ValueError("Kafka topic cannot be empty")

        if not key or not key.strip():
            raise ValueError("Kafka message key cannot be empty")

        delivery_result: dict[str, Any] = {
            "error": None,
            "delivered": False,
        }

        def on_delivery(err, message) -> None:
            if err is not None:
                delivery_result["error"] = str(err)
                logger.error(
                    "Kafka delivery failed: %s",
                    err,
                )
                return

            delivery_result["delivered"] = True

            logger.info(
                "Kafka message delivered: topic=%s partition=%s offset=%s",
                message.topic(),
                message.partition(),
                message.offset(),
            )

        self.producer.produce(
            topic=topic,
            key=key.encode("utf-8"),
            value=self.serialize_event(event),
            callback=on_delivery,
        )

        remaining = self.producer.flush(self.timeout_seconds)

        if remaining > 0:
            raise TimeoutError(
                f"Kafka delivery timed out; {remaining} message(s) remain"
            )

        if delivery_result["error"] is not None:
            raise RuntimeError(
                f"Kafka delivery failed: {delivery_result['error']}"
            )

        if not delivery_result["delivered"]:
            raise RuntimeError(
                "Kafka delivery callback did not confirm delivery"
            )

    def close(self) -> None:
        remaining = self.producer.flush(self.timeout_seconds)

        if remaining > 0:
            logger.warning(
                "%s Kafka message(s) remain during shutdown",
                remaining,
            )
