from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


ClassificationIntent = Literal[
    "knowledge_question",
    "customer_information",
    "ticket_update",
    "resolution_request",
    "human_assistance",
    "unclear",
]

ClassificationCategory = Literal[
    "account_access",
    "billing",
    "technical_support",
    "order_management",
    "product_information",
    "subscription",
    "complaint",
    "general",
    "unknown",
]

ClassificationPriority = Literal[
    "low",
    "medium",
    "high",
    "urgent",
]

RecommendedAgent = Literal[
    "rag_agent",
    "customer_agent",
    "resolution_agent",
    "escalation_agent",
]


class ClassificationOutput(BaseModel):
    """
    Validated classification result produced by the Classification Agent.

    This is a recommendation for the Supervisor, not an execution command.
    """

    model_config = ConfigDict(extra="forbid")

    intent: ClassificationIntent = Field(
        description="The primary intent of the customer's request."
    )

    category: ClassificationCategory = Field(
        description="The support category associated with the request."
    )

    priority: ClassificationPriority = Field(
        description="The recommended support priority."
    )

    confidence: float = Field(
        ge=0.0,
        le=1.0,
        strict=True,
        description="Classification confidence between 0 and 1."
    )

    recommended_agent: RecommendedAgent | None = Field(
        description=(
            "Recommended specialist agent, or null when the request "
            "cannot be routed confidently."
        )
    )

    requires_human: bool = Field(
        description="Whether human review or assistance is recommended."
    )

    reasoning_summary: str = Field(
        min_length=1,
        max_length=300,
        description="Brief explanation of the classification."
    )
