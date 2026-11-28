"""
app/services/notification_service.py
Member 6 — Business logic for Notification & Approval Workflow (SRS §2.4).

Responsibilities
----------------
list_notifications   GET  /notifications          — paginated, role-scoped
approve_notification PUT  /notifications/{id}/approve
reject_notification  POST /notifications/{id}/reject
edit_notification    PATCH /notifications/{id}/edit
"""

from __future__ import annotations #permits forward references like using class name before it is defined later in the code

import logging #framework to track system events, warning states, execution histories
import math
import uuid
from datetime import datetime, timezone, timedelta
from typing import Optional  #allows datype be tobe None or a specific type

from fastapi import HTTPException, status #HTTPException -used to short-circuit a request and immediately send an HTTP error response
#status - A utility module filled with semantic HTTP code aliases (e.g., status.HTTP_404_NOT_FOUND)
from sqlalchemy import select, func, and_, or_
from sqlalchemy.ext.asyncio import AsyncSession #allows asynchronous db communication
from sqlalchemy.orm import joinedload

from app.models.replenishment_notification import (
    NotificationStatus,
    ReplenishmentNotification,
)
from app.models.replenishment_order import ReplenishmentOrder, OrderStatus
from app.models.audit_log import AuditLog
from app.schemas.notification import (
    ApproveNotificationRequest,
    EditNotificationRequest,
    NotificationOut,
    PaginatedNotifications,
    RejectNotificationRequest,
)

logger = logging.getLogger(__name__) #Instantiates a logger named after the current module path

# Statuses where no further action is meaningful for EMPLOYEE
_CLOSED_STATUSES = {
    NotificationStatus.APPROVED,
    NotificationStatus.REJECTED,
    NotificationStatus.CANCELLED,
    NotificationStatus.SENT,
    NotificationStatus.ACKNOWLEDGED,
}


# ---------------------------------------------------------------------------
# Private helpers
# ---------------------------------------------------------------------------

def _utcnow() -> datetime:
    return datetime.now(tz=timezone.utc)


async def _get_or_404(
    db: AsyncSession,
    notification_id: uuid.UUID,
) -> ReplenishmentNotification:
    result = await db.execute(
        select(ReplenishmentNotification) #select query to fetch notif and associated sku deatils and supplier details on the go
        .options(
            joinedload(ReplenishmentNotification.sku),
            joinedload(ReplenishmentNotification.supplier),
        )
        .where(ReplenishmentNotification.notification_id == notification_id)
    )
    notif = result.scalars().first() #extracts the database model object directly
    if not notif:
        logger.warning("Notification %s not found", notification_id)
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Notification {notification_id} not found.",
        )
    return notif


async def _audit(
    db: AsyncSession,
    *,
    entity_id: uuid.UUID,
    sku_id: uuid.UUID,
    field_changed: str,
    old_value: Optional[str],
    new_value: Optional[str],
    changed_by: uuid.UUID,
) -> None:
    """Write one row to audit_log (shared table owned by Member 3 + Member 6)."""
    entry = AuditLog(
        entity_type="replenishment_notification",
        entity_id=entity_id,
        sku_id=sku_id,
        field_changed=field_changed,
        old_value=old_value,
        new_value=new_value,
        changed_by=changed_by,
        changed_at=_utcnow(),
    )
    db.add(entry)
    logger.debug(
        "audit | entity=%s field=%s  %s → %s  by=%s",
        entity_id, field_changed, old_value, new_value, changed_by,
    )


def _to_out(n: ReplenishmentNotification) -> NotificationOut:
    """Serialise ORM object → schema, safely resolving joined relationships."""
    sku_code = product_name = category = supplier_name = None

    if n.sku:
        sku_code = n.sku.sku_code
        product = getattr(n.sku, "product", None)
        if product:
            product_name = getattr(product, "name", None)
            raw_cat = getattr(product, "category", None)
            category = raw_cat.value if hasattr(raw_cat, "value") else raw_cat

    if n.supplier:
        supplier_name = n.supplier.name

    return NotificationOut(
        notification_id=n.notification_id,
        run_id=n.run_id,
        sku_id=n.sku_id,
        sku_code=sku_code or "",
        product_name=product_name,
        category=category,
        supplier_id=n.supplier_id,
        supplier_name=supplier_name,
        current_stock=n.current_stock,
        effective_safe_stock=n.effective_safe_stock,
        agent_recommended_qty=n.agent_recommended_qty,
        employee_adjusted_qty=n.employee_adjusted_qty,
        agent_rationale=n.agent_rationale,
        status=n.status,        # coerce_status validator handles enum → str
        actioned_by=n.actioned_by,
        action_note=n.action_note,
        actioned_at=n.actioned_at,
        created_at=n.created_at,
    )


# ---------------------------------------------------------------------------
# list_notifications
# ---------------------------------------------------------------------------

async def list_notifications(
    db: AsyncSession,
    *,
    current_user_id: uuid.UUID,
    current_user_role: str,
    status_filter: Optional[str],
    category_filter: Optional[str],
    page: int,
    size: int,
) -> PaginatedNotifications:
    """
    EMPLOYEE — sees PENDING notifications + those they personally actioned.
    ADMIN / SUPER_ADMIN — see everything.
    """
    logger.info(
        "list_notifications | user=%s role=%s status=%s category=%s page=%d size=%d",
        current_user_id, current_user_role, status_filter, category_filter, page, size,
    )

    conditions: list = []

    if current_user_role == "EMPLOYEE":
        conditions.append(
            or_(
                ReplenishmentNotification.status == NotificationStatus.PENDING,
                ReplenishmentNotification.actioned_by == current_user_id,
            )
        )

    if status_filter:
        try:
            s = NotificationStatus(status_filter.upper())
        except ValueError:
            valid = [e.value for e in NotificationStatus]
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid status '{status_filter}'. Allowed: {valid}",
            )
        conditions.append(ReplenishmentNotification.status == s)

    base_q = (
        select(ReplenishmentNotification)
        .options(
            joinedload(ReplenishmentNotification.sku),
            joinedload(ReplenishmentNotification.supplier),
        )
        .order_by(ReplenishmentNotification.created_at.desc())
    )
    if conditions:
        base_q = base_q.where(and_(*conditions))

    total: int = (
        await db.execute(select(func.count()).select_from(base_q.subquery()))
    ).scalar_one()

    rows = (
        await db.execute(base_q.offset(page * size).limit(size))
    ).scalars().unique().all()

    content = [_to_out(n) for n in rows]

    # Category is two joins away (notification → sku → product).
    # Post-filter is fine for now; replace with explicit join if query is slow.
    if category_filter: 
        content = [n for n in content if n.category == category_filter.upper()]
        total = len(content)

    logger.info("list_notifications → %d / %d records", len(content), total)
    return PaginatedNotifications(
        total_elements=total,
        total_pages=math.ceil(total / size) if size else 1,
        page=page,
        size=size,
        content=content,
    )


# ---------------------------------------------------------------------------
# approve_notification
# ---------------------------------------------------------------------------

async def approve_notification(
    db: AsyncSession,
    *, #* -  forces all args after this to be keyword args
    notification_id: uuid.UUID, 
    payload: ApproveNotificationRequest,
    current_user_id: uuid.UUID,
) -> NotificationOut:
    """
    PENDING → SENT.
    Optionally overrides agent qty (original preserved for audit).
    Creates ReplenishmentOrder with status ORDER_PLACED.
    """
    logger.info("approve_notification | id=%s user=%s", notification_id, current_user_id)
    #Logs an informational message with all incoming parameters. This is crucial for tracking down bugs in production.
    
    notif = await _get_or_404(db, notification_id)

    if notif.status != NotificationStatus.PENDING:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot approve: notification is already '{notif.status.value}'.",
        )

    # Record qty adjustment if employee changed it
    if payload.adjusted_qty and payload.adjusted_qty != notif.agent_recommended_qty:
        await _audit(
            db,
            entity_id=notif.notification_id,
            sku_id=notif.sku_id,
            field_changed="employee_adjusted_qty",
            old_value=str(notif.agent_recommended_qty),
            new_value=str(payload.adjusted_qty),
            changed_by=current_user_id,
        )
        notif.employee_adjusted_qty = payload.adjusted_qty

    final_qty = notif.employee_adjusted_qty or notif.agent_recommended_qty

    # Calculate expected delivery based on supplier lead time
    lead_time = getattr(notif.supplier, "lead_time_days", 7)
    delivery_date = _utcnow() + timedelta(days=lead_time)

    # Create the replenishment order
    order = ReplenishmentOrder(
        notification_id=notif.notification_id,
        sku_id=notif.sku_id,
        supplier_id=notif.supplier_id,
        ordered_qty=final_qty,
        status=OrderStatus.ORDER_PLACED,
        requested_delivery_date=delivery_date,
        expected_delivery_date=delivery_date,
        created_by=current_user_id,
    )
    db.add(order)
    logger.info(
        "ReplenishmentOrder created | sku=%s qty=%d supplier=%s",
        notif.sku_id, final_qty, notif.supplier_id,
    )

    # Transition notification status
    notif.status      = NotificationStatus.SENT
    notif.actioned_by = current_user_id
    notif.action_note = payload.approval_note
    notif.actioned_at = _utcnow()

    await db.commit()
    await db.refresh(notif)

    logger.info("Notification %s approved → SENT", notification_id)
    return _to_out(notif)


# ---------------------------------------------------------------------------
# reject_notification
# ---------------------------------------------------------------------------

async def reject_notification(
    db: AsyncSession,
    *,
    notification_id: uuid.UUID,
    payload: RejectNotificationRequest,
    current_user_id: uuid.UUID,
) -> NotificationOut:
    """
    PENDING → REJECTED.
    Mandatory rejection reason stored in action_note + audit_log.
    Agent may re-surface this in a future run if risk persists.
    """
    logger.info("reject_notification | id=%s user=%s", notification_id, current_user_id)

    notif = await _get_or_404(db, notification_id)

    if notif.status != NotificationStatus.PENDING:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot reject: notification is already '{notif.status.value}'.",
        )

    await _audit(
        db,
        entity_id=notif.notification_id,
        sku_id=notif.sku_id,
        field_changed="status",
        old_value=notif.status.value,
        new_value=NotificationStatus.REJECTED.value,
        changed_by=current_user_id,
    )

    notif.status      = NotificationStatus.REJECTED
    notif.actioned_by = current_user_id
    notif.action_note = payload.rejection_reason
    notif.actioned_at = _utcnow()

    await db.commit()
    await db.refresh(notif)

    logger.info("Notification %s rejected", notification_id)
    return _to_out(notif)


# ---------------------------------------------------------------------------
# edit_notification
# ---------------------------------------------------------------------------

async def edit_notification(
    db: AsyncSession,
    *,
    notification_id: uuid.UUID,
    payload: EditNotificationRequest,
    current_user_id: uuid.UUID,
    current_user_role: str,
) -> NotificationOut:
    """
    Edit employee_adjusted_qty.
    EMPLOYEE  — only when status is PENDING.
    ADMIN / SUPER_ADMIN — any non-closed status.
    Every change is written to audit_log.
    """
    logger.info(
        "edit_notification | id=%s user=%s role=%s",
        notification_id, current_user_id, current_user_role,
    )

    notif = await _get_or_404(db, notification_id)

    if current_user_role == "EMPLOYEE":
        if notif.status != NotificationStatus.PENDING:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Employees may only edit notifications with PENDING status.",
            )
    else:
        if notif.status in _CLOSED_STATUSES:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Notification is closed ('{notif.status.value}') and cannot be edited.",
            )

    old_qty = notif.employee_adjusted_qty or notif.agent_recommended_qty

    await _audit(
        db,
        entity_id=notif.notification_id,
        sku_id=notif.sku_id,
        field_changed="employee_adjusted_qty",
        old_value=str(old_qty),
        new_value=str(payload.adjusted_qty),
        changed_by=current_user_id,
    )

    notif.employee_adjusted_qty = payload.adjusted_qty
    if payload.edit_note:
        notif.action_note = payload.edit_note

    await db.commit()
    await db.refresh(notif)

    logger.info(
        "Notification %s qty edited %d → %d",
        notification_id, old_qty, payload.adjusted_qty,
    )
    return _to_out(notif) 

