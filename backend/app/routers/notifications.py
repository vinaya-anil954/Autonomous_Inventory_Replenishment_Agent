"""
app/routers/notifications.py
Member 6 — FastAPI router for Replenishment Notification & Approval (Section 2.4).

Endpoints:
  GET    /notifications                           — list (paginated, filtered)
  PUT    /notifications/{notificationId}/approve  — approve
  POST   /notifications/{notificationId}/reject   — reject
  PATCH  /notifications/{notificationId}/edit     — edit recommended qty
"""

import logging
import uuid
from typing import Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rbac import require_roles, get_current_user
from app.core.response import success_response
from app.database import get_async_db
from app.schemas.notification import (
    ApproveNotificationRequest,
    RejectNotificationRequest,
    EditNotificationRequest,
)
from app.services import notification_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/notifications", tags=["Notifications"])

_ALL_INTERNAL = ["EMPLOYEE", "ADMIN", "SUPER_ADMIN"]


# ---------------------------------------------------------------------------
# GET /notifications
# ---------------------------------------------------------------------------

@router.get("", summary="List replenishment notifications")
async def list_notifications(
    status: Optional[str] = Query(None, description="Filter by notification status."),
    category: Optional[str] = Query(None, description="Filter by product category."),
    page: int = Query(0, ge=0, description="Page number (0-indexed)."),
    size: int = Query(20, ge=1, le=100, description="Page size (max 100)."),
    db: AsyncSession = Depends(get_async_db),
    current_user=Depends(require_roles(*_ALL_INTERNAL)),
):
    logger.info(
        "GET /notifications | user=%s role=%s", current_user.user_id, current_user.role
    )
    result = await notification_service.list_notifications(
        db,
        current_user_id=uuid.UUID(current_user.user_id),
        current_user_role=current_user.role,
        status_filter=status,
        category_filter=category,
        page=page,
        size=size,
    )
    return success_response(result.model_dump(mode='json'))


# ---------------------------------------------------------------------------
# PUT /notifications/{notificationId}/approve
# ---------------------------------------------------------------------------

@router.put(
    "/{notification_id}/approve",
    summary="Approve a replenishment notification",
    status_code=status.HTTP_200_OK,
)
async def approve_notification(
    notification_id: uuid.UUID,
    body: ApproveNotificationRequest,
    db: AsyncSession = Depends(get_async_db),
    current_user=Depends(require_roles(*_ALL_INTERNAL)),
):
    logger.info(
        "PUT /notifications/%s/approve | user=%s", notification_id, current_user.user_id
    )
    result = await notification_service.approve_notification(
        db,
        notification_id=notification_id,
        payload=body,
        current_user_id=uuid.UUID(current_user.user_id),
    )
    return success_response(result.model_dump(mode='json'))


# ---------------------------------------------------------------------------
# POST /notifications/{notificationId}/reject
# ---------------------------------------------------------------------------

@router.post(
    "/{notification_id}/reject",
    summary="Reject a replenishment notification",
    status_code=status.HTTP_200_OK,
)
async def reject_notification(
    notification_id: uuid.UUID,
    body: RejectNotificationRequest,
    db: AsyncSession = Depends(get_async_db),
    current_user=Depends(require_roles(*_ALL_INTERNAL)),
):
    logger.info(
        "POST /notifications/%s/reject | user=%s", notification_id, current_user.user_id
    )
    result = await notification_service.reject_notification(
        db,
        notification_id=notification_id,
        payload=body,
        current_user_id=uuid.UUID(current_user.user_id),
    )
    return success_response(result.model_dump(mode='json'))


# ---------------------------------------------------------------------------
# PATCH /notifications/{notificationId}/edit
# ---------------------------------------------------------------------------

@router.patch(
    "/{notification_id}/edit",
    summary="Edit the recommended quantity on a notification",
    status_code=status.HTTP_200_OK,
)
async def edit_notification(
    notification_id: uuid.UUID,
    body: EditNotificationRequest,
    db: AsyncSession = Depends(get_async_db),
    current_user=Depends(require_roles(*_ALL_INTERNAL)),
):
    logger.info(
        "PATCH /notifications/%s/edit | user=%s role=%s",
        notification_id, current_user.user_id, current_user.role,
    )
    result = await notification_service.edit_notification(
        db,
        notification_id=notification_id,
        payload=body,
        current_user_id=uuid.UUID(current_user.user_id),
        current_user_role=current_user.role,
    )
    return success_response(result.model_dump(mode='json'))