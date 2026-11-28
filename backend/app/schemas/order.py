"""
app/schemas/order.py
Member 6 — Pydantic v2 schemas for Order endpoints.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Optional, List

from pydantic import BaseModel, Field, field_validator

from app.models.replenishment_order import OrderStatus


# ---------------------------------------------------------------------------
# Request schemas
# ---------------------------------------------------------------------------

class AcknowledgeOrderRequest(BaseModel):
    expected_delivery_date: date = Field(
        ..., description="Date the supplier commits to deliver."
    )
    supplier_note: Optional[str] = Field(None, max_length=500)


class UpdateOrderStatusRequest(BaseModel):
    status: str = Field(..., description="Target OrderStatus value.")
    update_note: Optional[str] = Field(None, max_length=500)
    cancellation_reason: Optional[str] = Field(
        None,
        max_length=500,
        description="Required when status = CANCELLED.",
    )

    @field_validator("status", mode="before")
    @classmethod
    def validate_status(cls, v: object) -> str:
        """Ensure the string maps to a valid OrderStatus."""
        raw = str(v).upper()
        try:
            OrderStatus(raw)
        except ValueError:
            valid = [s.value for s in OrderStatus]
            raise ValueError(f"Invalid status '{v}'. Allowed: {valid}")
        return raw


# ---------------------------------------------------------------------------
# Response schemas
# ---------------------------------------------------------------------------

class OrderOut(BaseModel):
    order_id: uuid.UUID
    notification_id: uuid.UUID
    sku_id: uuid.UUID
    sku_code: Optional[str]
    product_name: Optional[str]
    category: Optional[str]
    supplier_id: uuid.UUID
    supplier_name: Optional[str]
    ordered_qty: int
    status: str                      # serialised as enum .value
    requested_delivery_date: Optional[date]
    expected_delivery_date: Optional[date]
    cancelled_by: Optional[uuid.UUID]
    cancellation_reason: Optional[str]
    acknowledged_at: Optional[datetime]
    delivered_at: Optional[datetime]
    created_by: Optional[uuid.UUID]
    created_at: datetime

    model_config = {"from_attributes": True}

    @field_validator("status", mode="before")
    @classmethod
    def coerce_status(cls, v: object) -> str:
        if isinstance(v, OrderStatus):
            return v.value
        return str(v)


class PaginatedOrders(BaseModel):
    total_elements: int
    total_pages: int
    page: int
    size: int
    content: List[OrderOut]
