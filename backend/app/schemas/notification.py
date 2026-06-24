"""
app/schemas/notification.py
Member 6 — Pydantic v2 schemas for Notification endpoints.

Uses NotificationStatus from the model directly so enum values always stay in sync.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional, List

from pydantic import BaseModel, Field, field_validator

from app.models.replenishment_notification import NotificationStatus


# ---------------------------------------------------------------------------
# Request schemas
# ---------------------------------------------------------------------------

class ApproveNotificationRequest(BaseModel):
    adjusted_qty: Optional[int] = Field(
        None,
        gt=0,
        description="Optional employee override of agent's qty. Must be > 0 if provided.",
    )
    approval_note: Optional[str] = Field(None, max_length=500)


class RejectNotificationRequest(BaseModel):
    rejection_reason: str = Field(
        ...,
        min_length=1,
        max_length=500,
        description="Mandatory rejection reason — cannot be blank.",
    )


class EditNotificationRequest(BaseModel):
    adjusted_qty: int = Field(..., gt=0, description="New recommended quantity. Must be > 0.")
    edit_note: Optional[str] = Field(None, max_length=500)


# ---------------------------------------------------------------------------
# Response schemas
# ---------------------------------------------------------------------------

class NotificationOut(BaseModel):
    notification_id: uuid.UUID
    run_id: Optional[uuid.UUID]
    sku_id: uuid.UUID
    sku_code: str
    product_name: Optional[str]
    category: Optional[str]
    supplier_id: uuid.UUID
    supplier_name: Optional[str]
    current_stock: int
    effective_safe_stock: int
    agent_recommended_qty: int
    employee_adjusted_qty: Optional[int]
    agent_rationale: Optional[str]
    status: str                      # serialised as the enum's .value string
    actioned_by: Optional[uuid.UUID]
    action_note: Optional[str]
    actioned_at: Optional[datetime]
    created_at: datetime

    model_config = {"from_attributes": True}

    @field_validator("status", mode="before")
    @classmethod
    def coerce_status(cls, v: object) -> str:
        """Accept either a NotificationStatus enum member or a plain string."""
        if isinstance(v, NotificationStatus):
            return v.value
        return str(v)


class PaginatedNotifications(BaseModel):
    total_elements: int
    total_pages: int
    page: int
    size: int
    content: List[NotificationOut]
    