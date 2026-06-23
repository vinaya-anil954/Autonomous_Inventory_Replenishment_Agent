from uuid import UUID #
from datetime import datetime, date
from typing import Optional
from pydantic import BaseModel
import enum

class OrderStatus(str,enum.Enum): # defines a fixed set states gor order status 
    ORDER_PLACED = "ORDER_PLACED"
    ACKNOWLEDGED = "ACKNOWLEDGED"
    IN_TRANSIT = "IN_TRANSIT"
    DELIVERED = "DELIVERED"
    CANCELLED = "CANCELLED"

class OrderOut(BaseModel): #structure of payload API returns to frontend or user
    order_id: UUID
    notification_id: UUID
    sku_id: UUID
    supplier_id: UUID
    ordered_qty: Optional[int] = None
    status: OrderStatus
    requested_delivery_date: Optional[date] = None
    expected_delivery_date: Optional[date] = None
    cancelled_by: Optional[UUID] = None
    cancellation_reason: Optional[str] = None
    acknowledged_at: Optional[datetime] = None
    delivered_at: Optional[datetime] = None
    created_by: UUID
    created_at: datetime
 
    model_config = {"from_attributes": True}

class OrderAcknowledgeRequest(BaseModel): #the payload expectation when a supplier confirms theorder reception and processes it
    expected_delivery_date: date
    action_note: Optional[str] = None

class OrderStatusUpdateRequest(BaseModel): #schema used when manually altering the lifecycle state of an active order
    status: OrderStatus
    cancellation_reason: Optional[str]