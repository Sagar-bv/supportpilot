from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class TicketMessageCreate(BaseModel):
    sender_type: Literal["customer", "agent"]
    sender_id: int = Field(gt=0)
    body: str = Field(min_length=1, max_length=10000)


class TicketMessageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    ticket_id: int
    sender_type: str
    sender_id: int | None
    body: str
    created_at: datetime
