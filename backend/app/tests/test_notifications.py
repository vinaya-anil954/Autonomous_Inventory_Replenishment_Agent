"""
app/tests/test_notifications.py
Member 6 — Tests for Notification & Approval endpoints.

Uses shared conftest.py fixtures:
  async_client, db_session,
  employee_token, admin_token, super_admin_token, supplier_token

Run:  pytest tests/test_notifications.py -v
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

import pytest
import pytest_asyncio
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.replenishment_notification import (
    NotificationStatus,
    ReplenishmentNotification,
)


# ---------------------------------------------------------------------------
# Fixture
# ---------------------------------------------------------------------------

@pytest_asyncio.fixture
async def pending_notification(db_session: AsyncSession) -> ReplenishmentNotification:
    """PENDING notification with no foreign-key dependencies (NULLable FK columns)."""
    notif = ReplenishmentNotification(
        notification_id=uuid.uuid4(),
        run_id=uuid.uuid4(),
        sku_id=uuid.uuid4(),
        supplier_id=uuid.uuid4(),
        current_stock=40,
        effective_safe_stock=100,
        agent_recommended_qty=200,
        employee_adjusted_qty=None,
        agent_rationale="Projected stock will breach safe stock within lead time.",
        status=NotificationStatus.PENDING,
    )
    db_session.add(notif)
    await db_session.commit()
    await db_session.refresh(notif)
    return notif


def _nid(n: ReplenishmentNotification) -> str:
    return str(n.notification_id)


# ---------------------------------------------------------------------------
# GET /api/v1/notifications
# ---------------------------------------------------------------------------

class TestListNotifications:

    async def test_employee_gets_200(
        self,
        async_client: AsyncClient,
        employee_token: str,
        pending_notification: ReplenishmentNotification,
    ):
        r = await async_client.get(
            "/api/v1/notifications",
            headers={"Authorization": f"Bearer {employee_token}"},
        )
        assert r.status_code == 200
        body = r.json()
        assert body["success"] is True
        assert "content" in body["data"]

    async def test_admin_gets_200(
        self, async_client: AsyncClient, admin_token: str
    ):
        r = await async_client.get(
            "/api/v1/notifications",
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert r.status_code == 200

    async def test_supplier_gets_403(
        self, async_client: AsyncClient, supplier_token: str
    ):
        r = await async_client.get(
            "/api/v1/notifications",
            headers={"Authorization": f"Bearer {supplier_token}"},
        )
        assert r.status_code == 403

    async def test_no_token_gets_401(self, async_client: AsyncClient):
        r = await async_client.get("/api/v1/notifications")
        assert r.status_code == 401

    async def test_invalid_status_filter_gets_400(
        self, async_client: AsyncClient, admin_token: str
    ):
        r = await async_client.get(
            "/api/v1/notifications?status=BOGUS",
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert r.status_code == 400

    async def test_valid_status_filter(
        self,
        async_client: AsyncClient,
        employee_token: str,
        pending_notification: ReplenishmentNotification,
    ):
        r = await async_client.get(
            "/api/v1/notifications?status=PENDING",
            headers={"Authorization": f"Bearer {employee_token}"},
        )
        assert r.status_code == 200

    async def test_pagination_bounds(
        self, async_client: AsyncClient, employee_token: str
    ):
        r = await async_client.get(
            "/api/v1/notifications?page=0&size=5",
            headers={"Authorization": f"Bearer {employee_token}"},
        )
        assert r.status_code == 200
        assert r.json()["data"]["size"] == 5

    async def test_size_over_max_gets_422(
        self, async_client: AsyncClient, employee_token: str
    ):
        r = await async_client.get(
            "/api/v1/notifications?size=999",
            headers={"Authorization": f"Bearer {employee_token}"},
        )
        assert r.status_code == 422


# ---------------------------------------------------------------------------
# PUT /api/v1/notifications/{id}/approve
# ---------------------------------------------------------------------------

class TestApproveNotification:

    async def test_approve_no_override(
        self,
        async_client: AsyncClient,
        employee_token: str,
        pending_notification: ReplenishmentNotification,
    ):
        r = await async_client.put(
            f"/api/v1/notifications/{_nid(pending_notification)}/approve",
            headers={"Authorization": f"Bearer {employee_token}"},
            json={},
        )
        assert r.status_code == 200
        data = r.json()["data"]
        assert data["status"] == "SENT"

    async def test_approve_with_adjusted_qty(
        self,
        async_client: AsyncClient,
        admin_token: str,
        pending_notification: ReplenishmentNotification,
    ):
        r = await async_client.put(
            f"/api/v1/notifications/{_nid(pending_notification)}/approve",
            headers={"Authorization": f"Bearer {admin_token}"},
            json={"adjusted_qty": 150, "approval_note": "Fits warehouse capacity."},
        )
        assert r.status_code == 200
        assert r.json()["data"]["employee_adjusted_qty"] == 150

    async def test_approve_already_sent_gets_409(
        self,
        async_client: AsyncClient,
        employee_token: str,
        pending_notification: ReplenishmentNotification,
    ):
        nid = _nid(pending_notification)
        await async_client.put(
            f"/api/v1/notifications/{nid}/approve",
            headers={"Authorization": f"Bearer {employee_token}"},
            json={},
        )
        r = await async_client.put(
            f"/api/v1/notifications/{nid}/approve",
            headers={"Authorization": f"Bearer {employee_token}"},
            json={},
        )
        assert r.status_code == 409

    async def test_approve_nonexistent_gets_404(
        self, async_client: AsyncClient, employee_token: str
    ):
        r = await async_client.put(
            f"/api/v1/notifications/{uuid.uuid4()}/approve",
            headers={"Authorization": f"Bearer {employee_token}"},
            json={},
        )
        assert r.status_code == 404

    async def test_approve_zero_qty_gets_422(
        self,
        async_client: AsyncClient,
        employee_token: str,
        pending_notification: ReplenishmentNotification,
    ):
        r = await async_client.put(
            f"/api/v1/notifications/{_nid(pending_notification)}/approve",
            headers={"Authorization": f"Bearer {employee_token}"},
            json={"adjusted_qty": 0},
        )
        assert r.status_code == 422

    async def test_approve_negative_qty_gets_422(
        self,
        async_client: AsyncClient,
        employee_token: str,
        pending_notification: ReplenishmentNotification,
    ):
        r = await async_client.put(
            f"/api/v1/notifications/{_nid(pending_notification)}/approve",
            headers={"Authorization": f"Bearer {employee_token}"},
            json={"adjusted_qty": -5},
        )
        assert r.status_code == 422

    async def test_supplier_cannot_approve_gets_403(
        self,
        async_client: AsyncClient,
        supplier_token: str,
        pending_notification: ReplenishmentNotification,
    ):
        r = await async_client.put(
            f"/api/v1/notifications/{_nid(pending_notification)}/approve",
            headers={"Authorization": f"Bearer {supplier_token}"},
            json={},
        )
        assert r.status_code == 403


# ---------------------------------------------------------------------------
# POST /api/v1/notifications/{id}/reject
# ---------------------------------------------------------------------------

class TestRejectNotification:

    async def test_reject_success(
        self,
        async_client: AsyncClient,
        employee_token: str,
        pending_notification: ReplenishmentNotification,
    ):
        r = await async_client.post(
            f"/api/v1/notifications/{_nid(pending_notification)}/reject",
            headers={"Authorization": f"Bearer {employee_token}"},
            json={"rejection_reason": "Stock found in alternate warehouse."},
        )
        assert r.status_code == 200
        assert r.json()["data"]["status"] == "REJECTED"

    async def test_reject_missing_reason_gets_422(
        self,
        async_client: AsyncClient,
        employee_token: str,
        pending_notification: ReplenishmentNotification,
    ):
        r = await async_client.post(
            f"/api/v1/notifications/{_nid(pending_notification)}/reject",
            headers={"Authorization": f"Bearer {employee_token}"},
            json={},
        )
        assert r.status_code == 422

    async def test_reject_empty_reason_gets_422(
        self,
        async_client: AsyncClient,
        employee_token: str,
        pending_notification: ReplenishmentNotification,
    ):
        r = await async_client.post(
            f"/api/v1/notifications/{_nid(pending_notification)}/reject",
            headers={"Authorization": f"Bearer {employee_token}"},
            json={"rejection_reason": ""},
        )
        assert r.status_code == 422

    async def test_double_reject_gets_409(
        self,
        async_client: AsyncClient,
        admin_token: str,
        pending_notification: ReplenishmentNotification,
    ):
        nid = _nid(pending_notification)
        await async_client.post(
            f"/api/v1/notifications/{nid}/reject",
            headers={"Authorization": f"Bearer {admin_token}"},
            json={"rejection_reason": "First rejection."},
        )
        r = await async_client.post(
            f"/api/v1/notifications/{nid}/reject",
            headers={"Authorization": f"Bearer {admin_token}"},
            json={"rejection_reason": "Second rejection attempt."},
        )
        assert r.status_code == 409

    async def test_reject_nonexistent_gets_404(
        self, async_client: AsyncClient, employee_token: str
    ):
        r = await async_client.post(
            f"/api/v1/notifications/{uuid.uuid4()}/reject",
            headers={"Authorization": f"Bearer {employee_token}"},
            json={"rejection_reason": "Whatever."},
        )
        assert r.status_code == 404


# ---------------------------------------------------------------------------
# PATCH /api/v1/notifications/{id}/edit
# ---------------------------------------------------------------------------

class TestEditNotification:

    async def test_employee_can_edit_pending(
        self,
        async_client: AsyncClient,
        employee_token: str,
        pending_notification: ReplenishmentNotification,
    ):
        r = await async_client.patch(
            f"/api/v1/notifications/{_nid(pending_notification)}/edit",
            headers={"Authorization": f"Bearer {employee_token}"},
            json={"adjusted_qty": 175, "edit_note": "Increased for seasonal uplift."},
        )
        assert r.status_code == 200
        assert r.json()["data"]["employee_adjusted_qty"] == 175

    async def test_employee_cannot_edit_non_pending(
        self,
        async_client: AsyncClient,
        employee_token: str,
        db_session: AsyncSession,
        pending_notification: ReplenishmentNotification,
    ):
        pending_notification.status = NotificationStatus.REJECTED
        db_session.add(pending_notification)
        await db_session.commit()

        r = await async_client.patch(
            f"/api/v1/notifications/{_nid(pending_notification)}/edit",
            headers={"Authorization": f"Bearer {employee_token}"},
            json={"adjusted_qty": 50},
        )
        assert r.status_code == 403

    async def test_admin_can_edit_pending(
        self,
        async_client: AsyncClient,
        admin_token: str,
        pending_notification: ReplenishmentNotification,
    ):
        r = await async_client.patch(
            f"/api/v1/notifications/{_nid(pending_notification)}/edit",
            headers={"Authorization": f"Bearer {admin_token}"},
            json={"adjusted_qty": 300},
        )
        assert r.status_code == 200

    async def test_admin_cannot_edit_closed(
        self,
        async_client: AsyncClient,
        admin_token: str,
        db_session: AsyncSession,
        pending_notification: ReplenishmentNotification,
    ):
        pending_notification.status = NotificationStatus.SENT
        db_session.add(pending_notification)
        await db_session.commit()

        r = await async_client.patch(
            f"/api/v1/notifications/{_nid(pending_notification)}/edit",
            headers={"Authorization": f"Bearer {admin_token}"},
            json={"adjusted_qty": 100},
        )
        assert r.status_code == 409

    async def test_edit_zero_qty_gets_422(
        self,
        async_client: AsyncClient,
        employee_token: str,
        pending_notification: ReplenishmentNotification,
    ):
        r = await async_client.patch(
            f"/api/v1/notifications/{_nid(pending_notification)}/edit",
            headers={"Authorization": f"Bearer {employee_token}"},
            json={"adjusted_qty": 0},
        )
        assert r.status_code == 422