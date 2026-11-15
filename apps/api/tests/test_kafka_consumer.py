import json

import pytest
import threading
from app.workers.kafka_consumer import KafkaEventConsumer


class FakeMessage:
    def __init__(self, value, key=b"test-key"):
        self._value = value
        self._key = key

    def value(self):
        return self._value

    def key(self):
        return self._key

    def topic(self):
        return "knowledge.article.events"

    def partition(self):
        return 0

    def offset(self):
        return 10

    def timestamp(self):
        return (1, 123456789)


class FakeConsumer:
    def __init__(self):
        self.committed = []

    def commit(self, *, message, asynchronous):
        self.committed.append((message, asynchronous))


class FakeProducer:
    def __init__(self, fail=False):
        self.messages = []
        self.fail = fail

    def publish(self, *, topic, key, event):
        if self.fail:
            raise RuntimeError("DLQ unavailable")

        self.messages.append({
            "topic": topic,
            "key": key,
            "event": event,
        })


@pytest.fixture
def consumer():
    instance = KafkaEventConsumer.__new__(KafkaEventConsumer)
    instance.consumer = FakeConsumer()
    instance.dlq_producer = FakeProducer()
    return instance


@pytest.fixture
def valid_event():
    return {
        "schema_version": 1,
        "event_id": "c144038d-6e52-4802-92fc-6591ead7d945",
        "tenant_id": 417,
        "event_type": "knowledge_article.created",
        "aggregate_type": "knowledge_article",
        "aggregate_id": "100",
        "payload": {
            "article_id": 100,
        },
    }


def test_successful_event_is_processed_and_committed(
    consumer,
    valid_event,
    monkeypatch,
):
    monkeypatch.setattr(
        "app.workers.kafka_consumer.process_knowledge_article_event",
        lambda event: "processed",
    )

    message = FakeMessage(
        json.dumps(valid_event).encode("utf-8")
    )

    result = consumer.process_message(message)

    assert result == "processed"
    assert len(consumer.consumer.committed) == 1
    assert consumer.consumer.committed[0][1] is False
    assert consumer.dlq_producer.messages == []


def test_duplicate_event_is_committed(
    consumer,
    valid_event,
    monkeypatch,
):
    monkeypatch.setattr(
        "app.workers.kafka_consumer.process_knowledge_article_event",
        lambda event: "duplicate",
    )

    message = FakeMessage(
        json.dumps(valid_event).encode("utf-8")
    )

    result = consumer.process_message(message)

    assert result == "duplicate"
    assert len(consumer.consumer.committed) == 1


def test_invalid_event_is_sent_to_dlq_and_committed(consumer):
    message = FakeMessage(
        json.dumps({"invalid": True}).encode("utf-8")
    )

    result = consumer.process_message(message)

    assert result == "dead_lettered"
    assert len(consumer.dlq_producer.messages) == 1
    assert consumer.dlq_producer.messages[0]["topic"] == (
        "knowledge.article.events.dlq"
    )
    assert len(consumer.consumer.committed) == 1


def test_invalid_json_is_sent_to_dlq_and_committed(consumer):
    message = FakeMessage(b"{invalid-json")

    result = consumer.process_message(message)

    assert result == "dead_lettered"
    assert len(consumer.dlq_producer.messages) == 1
    assert len(consumer.consumer.committed) == 1


def test_empty_message_is_sent_to_dlq_and_committed(consumer):
    message = FakeMessage(None)

    result = consumer.process_message(message)

    assert result == "dead_lettered"
    assert len(consumer.dlq_producer.messages) == 1
    assert len(consumer.consumer.committed) == 1


def test_processing_failure_does_not_commit(
    consumer,
    valid_event,
    monkeypatch,
):
    def fail_processing(event):
        raise RuntimeError("Database unavailable")

    monkeypatch.setattr(
        "app.workers.kafka_consumer.process_knowledge_article_event",
        fail_processing,
    )

    message = FakeMessage(
        json.dumps(valid_event).encode("utf-8")
    )

    with pytest.raises(RuntimeError, match="Database unavailable"):
        consumer.process_message(message)

    assert consumer.consumer.committed == []
    assert consumer.dlq_producer.messages == []


def test_dlq_failure_does_not_commit(consumer):
    consumer.dlq_producer = FakeProducer(fail=True)

    message = FakeMessage(
        json.dumps({"invalid": True}).encode("utf-8")
    )

    with pytest.raises(RuntimeError, match="DLQ unavailable"):
        consumer.process_message(message)

    assert consumer.consumer.committed == []


def test_known_integration_event_is_ignored_and_committed(
    consumer,
    monkeypatch,
):
    event = {
        "schema_version": 1,
        "event_type": "integration.test",
        "aggregate_type": "integration_test",
        "payload": {
            "test": True,
            "source": "manual-kafka-e2e-test",
        },
    }

    monkeypatch.setattr(
        "app.workers.kafka_consumer.process_knowledge_article_event",
        lambda event: "ignored",
    )

    message = FakeMessage(
        json.dumps(event).encode("utf-8")
    )

    result = consumer.process_message(message)

    assert result == "ignored"
    assert len(consumer.consumer.committed) == 1
    assert consumer.dlq_producer.messages == []


def test_request_shutdown_sets_stop_event(consumer):
    consumer._stop_event = threading.Event()

    consumer.request_shutdown()

    assert consumer._stop_event.is_set()


def test_run_forever_closes_resources_after_shutdown():
    class ShutdownFakeConsumer:
        def __init__(self, stop_event):
            self.stop_event = stop_event
            self.subscribed_topics = []
            self.closed = False
            self.poll_calls = 0

        def subscribe(self, topics):
            self.subscribed_topics = topics

        def poll(self, timeout):
            self.poll_calls += 1
            self.stop_event.set()
            return None

        def close(self):
            self.closed = True

    class ShutdownFakeProducer:
        def __init__(self):
            self.closed = False

        def close(self):
            self.closed = True

    instance = KafkaEventConsumer.__new__(KafkaEventConsumer)
    instance._stop_event = threading.Event()

    fake_consumer = ShutdownFakeConsumer(instance._stop_event)
    fake_producer = ShutdownFakeProducer()

    instance.consumer = fake_consumer
    instance.dlq_producer = fake_producer

    instance.run_forever()

    assert fake_consumer.poll_calls == 1
    assert fake_consumer.closed is True
    assert fake_producer.closed is True


def test_message_processing_retries_then_succeeds(
    consumer,
    monkeypatch,
):
    import threading

    consumer._stop_event = threading.Event()

    calls = {"count": 0}

    def flaky_processing(message):
        calls["count"] += 1

        if calls["count"] < 3:
            raise RuntimeError("Temporary database failure")

        return "processed"

    monkeypatch.setattr(
        consumer,
        "process_message",
        flaky_processing,
    )
    monkeypatch.setattr(
        "app.workers.kafka_consumer.MAX_PROCESSING_RETRIES",
        3,
    )
    monkeypatch.setattr(
        "app.workers.kafka_consumer.RETRY_BASE_DELAY_SECONDS",
        0,
    )

    result = consumer.process_message_with_retries(
        FakeMessage(b'{"test": true}')
    )

    assert result == "processed"
    assert calls["count"] == 3


def test_message_processing_stops_after_retry_limit(
    consumer,
    monkeypatch,
):
    import threading

    consumer._stop_event = threading.Event()

    calls = {"count": 0}

    def failing_processing(message):
        calls["count"] += 1
        raise RuntimeError("Database unavailable")

    monkeypatch.setattr(
        consumer,
        "process_message",
        failing_processing,
    )
    monkeypatch.setattr(
        "app.workers.kafka_consumer.MAX_PROCESSING_RETRIES",
        2,
    )
    monkeypatch.setattr(
        "app.workers.kafka_consumer.RETRY_BASE_DELAY_SECONDS",
        0,
    )

    with pytest.raises(
        RuntimeError,
        match="Database unavailable",
    ):
        consumer.process_message_with_retries(
            FakeMessage(b'{"test": true}')
        )

    assert calls["count"] == 3
    assert consumer.consumer.committed == []
