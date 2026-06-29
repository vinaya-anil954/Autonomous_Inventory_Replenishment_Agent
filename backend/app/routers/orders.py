"""
app/routers/orders.py
Member 6 — FastAPI router for Replenishment Order Management (Section 2.5).

Endpoints:
  GET   /orders                          — list orders (paginated, filtered)
  GET   /orders/{orderId}                — single order detail
  POST  /orders/{orderId}/acknowledge    — supplier acknowledges
  PATCH /orders/{orderId}/status         — status transition (state machine)
"""

import logging
import uuid
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rbac import require_roles
from app.core.response import success_response
from app.database import get_async_db
from app.schemas.order import AcknowledgeOrderRequest, UpdateOrderStatusRequest
from app.services import order_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/orders", tags=["Orders"])

_ALL_ROLES = ["EMPLOYEE", "ADMIN", "SUPER_ADMIN", "SUPPLIER"]
_INTERNAL   = ["EMPLOYEE", "ADMIN", "SUPER_ADMIN"]
_ADMIN_UP   = ["ADMIN", "SUPER_ADMIN"]
_SUPPLIER   = ["SUPPLIER"]


# ---------------------------------------------------------------------------
# GET /orders
# ---------------------------------------------------------------------------

@router.get("", summary="List replenishment orders")
async def list_orders(
    supplier_id: Optional[uuid.UUID] = Query(None),
    status_filter: Optional[str]     = Query(None, alias="status"),
    category: Optional[str]          = Query(None),
    from_date: Optional[datetime]    = Query(None),
    to_date: Optional[datetime]      = Query(None),
    page: int  = Query(0, ge=0),
    size: int  = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_async_db),
    current_user=Depends(require_roles(*_ALL_ROLES)),
):
    logger.info("GET /orders | user=%s role=%s", current_user.user_id, current_user.role)

    caller_supplier_id: Optional[uuid.UUID] = None
    if current_user.role == "SUPPLIER":
        if not current_user.supplier_id:
            from fastapi import HTTPException
            raise HTTPException(status_code=403, detail="Supplier account has no supplier_id configured.")
        caller_supplier_id = uuid.UUID(current_user.supplier_id)

    result = await order_service.list_orders(
        db,
        current_user_role=current_user.role,
        supplier_id_filter=supplier_id,
        status_filter=status_filter,
        category_filter=category,
        from_date=from_date,
        to_date=to_date,
        page=page,
        size=size,
        caller_supplier_id=caller_supplier_id,
    )
    return success_response(result.model_dump(mode='json'))


# ---------------------------------------------------------------------------
# GET /orders/{orderId}
# ---------------------------------------------------------------------------

@router.get("/{order_id}", summary="Get a single order by ID")
async def get_order(
    order_id: uuid.UUID,
    db: AsyncSession = Depends(get_async_db),
    current_user=Depends(require_roles(*_ALL_ROLES)),
):
    logger.info("GET /orders/%s | user=%s", order_id, current_user.user_id)

    caller_supplier_id: Optional[uuid.UUID] = None
    if current_user.role == "SUPPLIER":
        if not current_user.supplier_id:
            from fastapi import HTTPException
            raise HTTPException(status_code=403, detail="Supplier account has no supplier_id configured.")
        caller_supplier_id = uuid.UUID(current_user.supplier_id)

    result = await order_service.get_order_by_id(
        db,
        order_id=order_id,
        current_user_role=current_user.role,
        caller_supplier_id=caller_supplier_id,
    )
    return success_response(result.model_dump(mode='json'))


# ---------------------------------------------------------------------------
# POST /orders/{orderId}/acknowledge
# ---------------------------------------------------------------------------

@router.post(
    "/{order_id}/acknowledge",
    summary="Supplier acknowledges a replenishment order",
    status_code=status.HTTP_200_OK,
)
async def acknowledge_order(
    order_id: uuid.UUID,
    body: AcknowledgeOrderRequest,
    db: AsyncSession = Depends(get_async_db),
    current_user=Depends(require_roles(*_SUPPLIER)),
):
    logger.info(
        "POST /orders/%s/acknowledge | supplier=%s", order_id, current_user.supplier_id
    )
    if not current_user.supplier_id:
        from fastapi import HTTPException
        raise HTTPException(status_code=403, detail="Supplier account has no supplier_id configured.")
    result = await order_service.acknowledge_order(
        db,
        order_id=order_id,
        payload=body,
        caller_supplier_id=uuid.UUID(current_user.supplier_id),
    )
    return success_response(result.model_dump(mode='json'))


# ---------------------------------------------------------------------------
# PATCH /orders/{orderId}/status
# ---------------------------------------------------------------------------

@router.patch(
    "/{order_id}/status",
    summary="Update replenishment order status",
    status_code=status.HTTP_200_OK,
)
async def update_order_status(
    order_id: uuid.UUID,
    body: UpdateOrderStatusRequest,
    db: AsyncSession = Depends(get_async_db),
    current_user=Depends(require_roles("ADMIN", "SUPER_ADMIN", "SUPPLIER")),
):
    logger.info(
        "PATCH /orders/%s/status target=%s | user=%s role=%s",
        order_id, body.status, current_user.user_id, current_user.role,
    )

    caller_supplier_id: Optional[uuid.UUID] = None
    if current_user.role == "SUPPLIER":
        if not current_user.supplier_id:
            from fastapi import HTTPException
            raise HTTPException(status_code=403, detail="Supplier account has no supplier_id configured.")
        caller_supplier_id = uuid.UUID(current_user.supplier_id)

    result = await order_service.update_order_status(
        db,
        order_id=order_id,
        payload=body,
        current_user_id=uuid.UUID(current_user.user_id),
        current_user_role=current_user.role,
        caller_supplier_id=caller_supplier_id,
    )
    return success_response(result.model_dump(mode='json'))