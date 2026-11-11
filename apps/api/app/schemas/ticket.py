from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

TicketStatus = Literal[
    "open",
    "in_progress",
    "pending",
    "resolved",
    "closed",
]

TicketPriority = Literal["low", "medium", "high", "urgent"]


class TicketCreate(BaseModel):
    tenant_id: int = Field(gt=0)
    customer_id: int = Field(gt=0)
    subject: str = Field(min_length=1, max_length=255)
    description: str = Field(min_length=1)
    priority: TicketPriority = "medium"


class TicketUpdate(BaseModel):
    status: TicketStatus | None = None
    priority: TicketPriority | None = None
    assignee_id: int | None = Field(default=None, gt=0)


class TicketResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    tenant_id: int
    customer_id: int
    assignee_id: int | None
    subject: str
    description: str
    status: str
    priority: str
    created_at: datetime
    updated_at: datetime
