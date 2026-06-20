from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, Field


class NotificationCreate(BaseModel):
    """Payload accepted by the HTTP API when a notification is sent."""

    user_id: str = Field(..., examples=["user-123"])
    title: str = Field(..., examples=["Order shipped"])
    message: str = Field(..., examples=["Your order is on the way."])
    data: dict[str, Any] = Field(default_factory=dict)


class Notification(BaseModel):
    """Notification delivered to connected WebSocket clients."""

    id: str = Field(default_factory=lambda: str(uuid4()))
    user_id: str
    title: str
    message: str
    data: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    @classmethod
    def from_create(cls, payload: NotificationCreate) -> "Notification":
        return cls(**payload.model_dump())
