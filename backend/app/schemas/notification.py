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
'''
from uuid import UUID #import UUID type
from datetime import datetime #import python;s std date and time object 
from typing import Optional #Optional is a typehint to indicate that a value can be None or a specific type
from pydantic import BaseModel, field_validator #By inherting BaseModel your data automatically gets data parsing, type validation, and serialization
#field_validator - a decorator used to create custom validation rules for a Pydantic model
import enum # python's built in enumeraton library to create a set of fixed named constants

class NotificationStatus(str, enum.Enum): # an enum class for notification status, if any value other than ones listed, Pydantic throws a validation error
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    CANCELLED = "CANCELLED"
    SENT = "SENT"
    ACKNOWLEDGED = "ACKNOWLEDGED"

class NotificationOut(BaseModel): #the exact shape of the data that the API will return to a user or frontend
    notification_id: UUID #all 4 below fields must be valid UUIDs
    run_id: UUID
    sku_id: UUID
    supplier_id: UUID
    current_stock: Optional[int] =None #these fields are allowed to be missing, None by default
    effective_safe_stock: Optional[int] = None
    agent_recommended_qty: Optional[int] = None
    employee_adjusted_qty: Optional[int] = None
    agent_rationale: Optional[str] = None #string that tells why the agent gave this reorder amt
    status: NotificationStatus
    actioned_by: Optional[UUID] = None
    action_note: Optional[str] = None
    actioned_at: Optional[datetime] = None
    created_at: datetime

    model_config = {"from_attributes": True} # this setting allows Pydantic to read data from ORM  objects like SQLALchemy db objs


class NotificationApproveRequest(BaseModel): #define and validate data coming into your API from a client request
    adjusted_qty: Optional[int] = None #optional fields a user can approve a notification as-is or adjust qty and give a note
    action_note: Optional[str] = None

    @field_validator("adjusted_qty") #custom validator targeted for adjusted_qty.
    @classmethod #Pydantic v2 needs field validators to be classmethods
    def qty_must_be_positive(cls,v): #v is the value passed in as adjusted_qty
        if v is not None and v <= 0:
            raise ValueError("adjusted_qty must be a positive integer")
        return v
    
class NotificationRejectRequest(BaseModel): #schema used when user hits /reject endpoint
    action_note: str

class NotificationEditRequest(BaseModel): #schema used when user wants to edit an existing notification
    adjusted_qty: int #mandatory field since edit is used
    action_note: Optional[str] = None #optional note explaining why edit was made

    @field_validator("adjusted_qty")
    @classmethod
    def qty_must_be_positive(cls,v):
        if v<=0:
            raise ValueError("adjusted_qty must be a positive integer")
        return v
'''
    