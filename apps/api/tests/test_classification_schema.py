import pytest
from pydantic import ValidationError

from app.schemas.classification import ClassificationOutput


def valid_classification():
    return {
        "intent": "knowledge_question",
        "category": "account_access",
        "priority": "high",
        "confidence": 0.94,
        "recommended_agent": "rag_agent",
        "requires_human": False,
        "reasoning_summary": "The customer needs help accessing an account.",
    }


def test_valid_classification_output():
    result = ClassificationOutput(**valid_classification())

    assert result.intent == "knowledge_question"
    assert result.category == "account_access"
    assert result.priority == "high"
    assert result.confidence == 0.94
    assert result.recommended_agent == "rag_agent"
    assert result.requires_human is False


def test_unclear_request_can_have_no_recommended_agent():
    data = valid_classification()
    data.update({
        "intent": "unclear",
        "category": "unknown",
        "recommended_agent": None,
        "requires_human": True,
    })

    result = ClassificationOutput(**data)

    assert result.recommended_agent is None
    assert result.requires_human is True


@pytest.mark.parametrize(
    "field,value",
    [
        ("intent", "refund_everything"),
        ("category", "unregistered_category"),
        ("priority", "critical"),
        ("recommended_agent", "arbitrary_agent"),
    ],
)
def test_rejects_unsupported_classification_values(field, value):
    data = valid_classification()
    data[field] = value

    with pytest.raises(ValidationError):
        ClassificationOutput(**data)


@pytest.mark.parametrize(
    "confidence",
    [-0.1, 1.1, True],
)
def test_rejects_invalid_confidence(confidence):
    data = valid_classification()
    data["confidence"] = confidence

    with pytest.raises(ValidationError):
        ClassificationOutput(**data)


def test_rejects_missing_required_fields():
    data = valid_classification()
    del data["intent"]

    with pytest.raises(ValidationError):
        ClassificationOutput(**data)


def test_rejects_unexpected_fields():
    data = valid_classification()
    data["tenant_id"] = 999

    with pytest.raises(ValidationError):
        ClassificationOutput(**data)


def test_rejects_empty_reasoning_summary():
    data = valid_classification()
    data["reasoning_summary"] = ""

    with pytest.raises(ValidationError):
        ClassificationOutput(**data)


def test_rejects_reasoning_summary_over_300_characters():
    data = valid_classification()
    data["reasoning_summary"] = "x" * 301

    with pytest.raises(ValidationError):
        ClassificationOutput(**data)
