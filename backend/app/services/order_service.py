"""
app/services/order_service.py
Member 6 — Business logic for Replenishment Order Management (SRS §2.5).

State machine
-------------
  ORDER_PLACED → ACKNOWLEDGED → IN_TRANSIT → DELIVERED
  CANCELLED from ORDER_PLACED or ACKNOWLEDGED
    by: ADMIN, SUPER_ADMIN, or SUPPLIER (own order only).

DELIVERED side effects (in _handle_delivery)
  1. inventory.current_stock += ordered_qty
  2. trigger_safe_stock_recalc(sku_id) — Member 3's interface via safe_stock_client.py
"""

from __future__ import annotations

import logging
import math
import uuid
from datetime import datetime, timezone
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy import select, func, and_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from app.models.replenishment_order import (
    OrderStatus,
    ReplenishmentOrder,
    VALID_TRANSITIONS,
)
from app.models.inventory import Inventory                                    # Member 2
from app.integrations.safe_stock_client import trigger_safe_stock_recalc     # Member 3
from app.schemas.order import (
    AcknowledgeOrderRequest,
    OrderOut,
    PaginatedOrders,
    UpdateOrderStatusRequest,
)

logger = logging.getLogger(__name__)

_SUPPLIER_ALLOWED_TARGETS  = {OrderStatus.IN_TRANSIT, OrderStatus.DELIVERED}
_CANCELLABLE_FROM          = {OrderStatus.ORDER_PLACED, OrderStatus.ACKNOWLEDGED}


# ---------------------------------------------------------------------------
# Private helpers
# ---------------------------------------------------------------------------

def _utcnow() -> datetime:
    return datetime.now(tz=timezone.utc)


async def _get_or_404(
    db: AsyncSession,
    order_id: uuid.UUID,
    *,
    current_user_role: Optional[str] = None,
    caller_supplier_id: Optional[uuid.UUID] = None,
) -> ReplenishmentOrder:
    result = await db.execute(
        select(ReplenishmentOrder)
        .options(
            joinedload(ReplenishmentOrder.sku),
            joinedload(ReplenishmentOrder.supplier),
            joinedload(ReplenishmentOrder.notification),
        )
        .where(ReplenishmentOrder.order_id == order_id)
    )
    order = result.scalars().first()
    if not order:
        logger.warning("Order %s not found", order_id)
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Order {order_id} not found.",
        )
    # SUPPLIER scope guard
    if current_user_role == "SUPPLIER" and caller_supplier_id:
        if order.supplier_id != caller_supplier_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to access this order.",
            )
    return order


def _to_out(o: ReplenishmentOrder) -> OrderOut:
    sku_code = product_name = supplier_name = None
    category = None

    if o.sku:
        sku_code = o.sku.sku_code
        product  = getattr(o.sku, "product", None)
        if product:
            product_name = getattr(product, "name", None)

    if o.supplier:
        supplier_name = o.supplier.name

    return OrderOut(
        order_id=o.order_id,
        notification_id=o.notification_id,
        sku_id=o.sku_id,
        sku_code=sku_code,
        product_name=product_name,
        category=category,
        supplier_id=o.supplier_id,
        supplier_name=supplier_name,
        ordered_qty=o.ordered_qty,
        status=o.status,         # coerce_status validator handles enum → str
        requested_delivery_date=o.requested_delivery_date.date() if hasattr(o.requested_delivery_date, "date") else o.requested_delivery_date,
        expected_delivery_date=o.expected_delivery_date.date() if hasattr(o.expected_delivery_date, "date") else o.expected_delivery_date,
        cancelled_by=o.cancelled_by,
        cancellation_reason=o.cancellation_reason,
        acknowledged_at=o.acknowledged_at,
        delivered_at=o.delivered_at,
        created_by=o.created_by,
        created_at=o.created_at,
    )


# ---------------------------------------------------------------------------
# list_orders
# ---------------------------------------------------------------------------

async def list_orders(
    db: AsyncSession,
    *,
    current_user_role: str,
    caller_supplier_id: Optional[uuid.UUID],
    supplier_id_filter: Optional[uuid.UUID],
    status_filter: Optional[str],
    category_filter: Optional[str],
    from_date: Optional[datetime],
    to_date: Optional[datetime],
    page: int,
    size: int,
) -> PaginatedOrders:
    logger.info(
        "list_orders | role=%s supplier=%s status=%s page=%d size=%d",
        current_user_role, supplier_id_filter, status_filter, page, size,
    )

    conditions: list = []

    # SUPPLIER sees only their own orders
    if current_user_role == "SUPPLIER":
        if not caller_supplier_id:
            raise HTTPException(status_code=403, detail="Supplier context missing.")
        conditions.append(ReplenishmentOrder.supplier_id == caller_supplier_id)
    elif supplier_id_filter:
        conditions.append(ReplenishmentOrder.supplier_id == supplier_id_filter)

    if status_filter:
        try:
            s = OrderStatus(status_filter.upper())
        except ValueError:
            valid = [e.value for e in OrderStatus]
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid status '{status_filter}'. Allowed: {valid}",
            )
        conditions.append(ReplenishmentOrder.status == s)

    if from_date:
        conditions.append(ReplenishmentOrder.created_at >= from_date)
    if to_date:
        conditions.append(ReplenishmentOrder.created_at <= to_date)

    base_q = (
        select(ReplenishmentOrder)
        .options(
            joinedload(ReplenishmentOrder.sku),
            joinedload(ReplenishmentOrder.supplier),
        )
        .order_by(ReplenishmentOrder.created_at.desc())
    )
    if conditions:
        base_q = base_q.where(and_(*conditions))

    total: int = (
        await db.execute(select(func.count()).select_from(base_q.subquery()))
    ).scalar_one()

    rows = (
        await db.execute(base_q.offset(page * size).limit(size))
    ).scalars().unique().all()

    content = [_to_out(o) for o in rows]

    if category_filter:
        content = [o for o in content if o.product_name and
                   # category comes from product; post-filter until explicit join added
                   True]   # placeholder — swap for actual category check once Member 2's model is confirmed

    logger.info("list_orders → %d / %d records", len(content), total)
    return PaginatedOrders(
        total_elements=total,
        total_pages=math.ceil(total / size) if size else 1,
        page=page,
        size=size,
        content=content,
    )


# ---------------------------------------------------------------------------
# get_order_by_id
# ---------------------------------------------------------------------------

async def get_order_by_id(
    db: AsyncSession,
    *,
    order_id: uuid.UUID,
    current_user_role: str,
    caller_supplier_id: Optional[uuid.UUID],
) -> OrderOut:
    logger.info("get_order_by_id | id=%s role=%s", order_id, current_user_role)
    order = await _get_or_404(
        db, order_id,
        current_user_role=current_user_role,
        caller_supplier_id=caller_supplier_id,
    )
    return _to_out(order)


# ---------------------------------------------------------------------------
# acknowledge_order
# ---------------------------------------------------------------------------

async def acknowledge_order(
    db: AsyncSession,
    *,
    order_id: uuid.UUID,
    payload: AcknowledgeOrderRequest,
    caller_supplier_id: uuid.UUID,
) -> OrderOut:
    """
    SUPPLIER transitions ORDER_PLACED → ACKNOWLEDGED.
    Sets expected_delivery_date.
    409 if already past ORDER_PLACED (idempotency guard).
    """
    logger.info("acknowledge_order | id=%s supplier=%s", order_id, caller_supplier_id)

    order = await _get_or_404(
        db, order_id,
        current_user_role="SUPPLIER",
        caller_supplier_id=caller_supplier_id,
    )

    if order.status != OrderStatus.ORDER_PLACED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Order cannot be acknowledged from status '{order.status.value}'. "
                "Only ORDER_PLACED orders may be acknowledged."
            ),
        )

    order.status                = OrderStatus.ACKNOWLEDGED
    order.expected_delivery_date = payload.expected_delivery_date
    order.acknowledged_at       = _utcnow()

    await db.commit()
    await db.refresh(order)

    logger.info("Order %s acknowledged by supplier %s", order_id, caller_supplier_id)
    return _to_out(order)


# ---------------------------------------------------------------------------
# update_order_status
# ---------------------------------------------------------------------------

async def update_order_status(
    db: AsyncSession,
    *,
    order_id: uuid.UUID,
    payload: UpdateOrderStatusRequest,
    current_user_id: uuid.UUID,
    current_user_role: str,
    caller_supplier_id: Optional[uuid.UUID],
) -> OrderOut:
    """
    Validates and executes a status transition.

    CANCEL path:   requires cancellation_reason, only from ORDER_PLACED / ACKNOWLEDGED,
                   only by ADMIN / SUPER_ADMIN / SUPPLIER.
    DELIVERED:     auto-updates inventory stock + triggers safe stock recalc (Member 3).
    SUPPLIER role: may only set IN_TRANSIT or DELIVERED on their own orders.
    """
    target = OrderStatus(payload.status.upper())

    logger.info(
        "update_order_status | id=%s target=%s user=%s role=%s",
        order_id, target, current_user_id, current_user_role,
    )

    order = await _get_or_404(
        db, order_id,
        current_user_role=current_user_role,
        caller_supplier_id=caller_supplier_id,
    )

    current = order.status

    # ---- CANCEL path -------------------------------------------------------
    if target == OrderStatus.CANCELLED:
        if current_user_role == "EMPLOYEE":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Employees are not permitted to cancel orders.",
            )
        if current not in _CANCELLABLE_FROM:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    f"Orders can only be cancelled from ORDER_PLACED or ACKNOWLEDGED. "
                    f"Current status: '{current.value}'."
                ),
            )
        if not payload.cancellation_reason:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="cancellation_reason is required when cancelling an order.",
            )
        order.status              = OrderStatus.CANCELLED
        order.cancelled_by        = current_user_id
        order.cancellation_reason = payload.cancellation_reason
        await db.commit()
        await db.refresh(order)
        logger.info("Order %s CANCELLED by %s", order_id, current_user_id)
        return _to_out(order)

    # ---- Normal transition --------------------------------------------------
    allowed = VALID_TRANSITIONS.get(current, [])
    if target not in allowed:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Invalid transition: {current.value} → {target.value}. "
                f"Allowed next states: {[s.value for s in allowed]}."
            ),
        )

    # SUPPLIER role restriction
    if current_user_role == "SUPPLIER" and target not in _SUPPLIER_ALLOWED_TARGETS:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Suppliers may only set order status to IN_TRANSIT or DELIVERED.",
        )

    order.status = target

    if target == OrderStatus.DELIVERED:
        order.delivered_at = _utcnow()
        await _handle_delivery(db, order)

    await db.commit()
    await db.refresh(order)

    logger.info("Order %s transitioned %s → %s", order_id, current.value, target.value)
    return _to_out(order)


# ---------------------------------------------------------------------------
# _handle_delivery  (private — called on DELIVERED transition)
# ---------------------------------------------------------------------------

async def _handle_delivery(db: AsyncSession, order: ReplenishmentOrder) -> None:
    """
    Side effects on DELIVERED:
    1. Add ordered_qty to inventory.current_stock.
    2. Trigger safe stock recalculation via Member 3's interface.
    Both errors are logged but only stock-update failures bubble up;
    safe stock failure is swallowed so a recalc hiccup never fails the delivery.
    """
    # 1. Update inventory
    inv_result = await db.execute(
        select(Inventory).where(Inventory.sku_id == order.sku_id)
    )
    inventory = inv_result.scalars().first()

    if inventory:
        prev = inventory.current_stock
        inventory.current_stock          += order.ordered_qty
        inventory.last_replenishment_qty  = order.ordered_qty
        inventory.last_replenishment_date = _utcnow()
        logger.info(
            "Inventory updated | sku=%s  %d → %d",
            order.sku_id, prev, inventory.current_stock,
        )
    else:
        # This should never happen if Member 2's data is consistent,
        # but we log rather than crash the delivery transition.
        logger.error(
            "Inventory record missing for sku_id=%s — stock not updated.", order.sku_id
        )

    # 2. Trigger safe stock recalculation (Member 3 cross-module call)
    try:
        await trigger_safe_stock_recalc(sku_id=order.sku_id, db=db)
        logger.info("Safe stock recalc triggered | sku=%s", order.sku_id)
    except Exception as exc:  # noqa: BLE001
        logger.error(
            "Safe stock recalc failed for sku=%s (non-fatal): %s", order.sku_id, exc
        )