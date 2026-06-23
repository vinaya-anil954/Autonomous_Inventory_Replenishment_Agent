from uuid import UUID
from datetime import datetime, timezone
from typing import Optional
from sqlalchemy.orm import Session
from fastapi import HTTPException

from app.models.replenishment_notification import ReplenishmentNotification, NotificationStatus
from app.models.replenishment_order import ReplenishmentOrder
from app.models.audit_log import AuditLog
from app.schemas.notification import (
    NotificationApproveRequest,
    NotificationRejectRequest,
    NotificationEditRequest
)

#Statuses where no further edits are permitted
CLOSED_NOTIFICATION_STATUSES = {
    NotificationStatus.REJECTED,
    NotificationStatus.CANCELLED,
}

def get_notifications(
        db: Session,
        current_user_id: UUID,
        current_user_role: str,
        status: Optional[str],
        page: int,
        size: int,
) -> list[ReplenishmentNotification]:
    """
    Retuen paginated list of notifications.
    All non-supplier roles see all notifications.
    Supplier is blocked at the router before reaching here.
    """

    query = db.query(ReplenishmentNotification)

    