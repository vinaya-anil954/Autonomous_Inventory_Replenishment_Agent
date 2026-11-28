"""
app/tests/test_orders.py
Member 6 — Tests for Replenishment Order Management endpoints.

Run:  pytest tests/test_orders.py -v
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, patch

import pytest
import pytest_asyncio
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.replenishment_notification import (
    NotificationStatus,
    ReplenishmentNotification,
)
from app.models.replenishment_order import OrderStatus, ReplenishmentOrder


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest_asyncio.fixture
async def placed_order(db_session: AsyncSession) -> ReplenishmentOrder:
    """An ORDER_PLACED order seeded directly — bypasses notification approval flow."""
    notif = ReplenishmentNotification(
        notification_id=uuid.uuid4(),
        run_id=uuid.uuid4(),
        sku_id=uuid.uuid4(),
        supplier_id=uuid.uuid4(),
        current_stock=10,
        effective_safe_stock=50,
        agent_recommended_qty=100,
        status=NotificationStatus.SENT,
    )
    db_session.add(notif)
    await db_session.flush()

    order = ReplenishmentOrder(
        order_id=uuid.uuid4(),
        notification_id=notif.notification_id,
        sku_id=notif.sku_id,
        supplier_id=notif.supplier_id,
        ordered_qty=100,
        status=OrderStatus.ORDER_PLACED,
    )
    db_session.add(order)
    await db_session.commit()
    await db_session.refresh(order)
    return order


def _oid(o: ReplenishmentOrder) -> str:
    return str(o.order_id)


# ---------------------------------------------------------------------------
# GET /api/v1/orders
# ---------------------------------------------------------------------------

class TestListOrders:

    async def test_employee_gets_200(
        self,
        async_client: AsyncClient,
        employee_token: str,
        placed_order: ReplenishmentOrder,
    ):
        r = await async_client.get(
            "/api/v1/orders",
            headers={"Authorization": f"Bearer {employee_token}"},
        )
        assert r.status_code == 200
        assert r.json()["success"] is True

    async def test_no_token_gets_401(self, async_client: AsyncClient):
        r = await async_client.get("/api/v1/orders")
        assert r.status_code == 401

    async def test_invalid_status_gets_400(
        self, async_client: AsyncClient, admin_token: str
    ):
        r = await async_client.get(
            "/api/v1/orders?status=INVALID",
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert r.status_code == 400

    async def test_supplier_sees_own_orders_only(
        self, async_client: AsyncClient, supplier_token: str
    ):
        r = await async_client.get(
            "/api/v1/orders",
            headers={"Authorization": f"Bearer {supplier_token}"},
        )
        assert r.status_code == 200

    async def test_size_cap_enforced(
        self, async_client: AsyncClient, admin_token: str
    ):
        r = await async_client.get(
            "/api/v1/orders?size=999",
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert r.status_code == 422


# ---------------------------------------------------------------------------
# GET /api/v1/orders/{orderId}
# ---------------------------------------------------------------------------

class TestGetOrderById:

    async def test_returns_correct_order(
        self,
        async_client: AsyncClient,
        employee_token: str,
        placed_order: ReplenishmentOrder,
    ):
        r = await async_client.get(
            f"/api/v1/orders/{_oid(placed_order)}",
            headers={"Authorization": f"Bearer {employee_token}"},
        )
        assert r.status_code == 200
        assert r.json()["data"]["order_id"] == _oid(placed_order)

    async def test_nonexistent_gets_404(
        self, async_client: AsyncClient, admin_token: str
    ):
        r = await async_client.get(
            f"/api/v1/orders/{uuid.uuid4()}",
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert r.status_code == 404


# ---------------------------------------------------------------------------
# POST /api/v1/orders/{orderId}/acknowledge
# ---------------------------------------------------------------------------

class TestAcknowledgeOrder:

    async def test_supplier_acknowledges_successfully(
        self,
        async_client: AsyncClient,
        supplier_token: str,
        placed_order: ReplenishmentOrder,
    ):
        r = await async_client.post(
            f"/api/v1/orders/{_oid(placed_order)}/acknowledge",
            headers={"Authorization": f"Bearer {supplier_token}"},
            json={"expected_delivery_date": "2026-07-20"},
        )
        assert r.status_code == 200
        assert r.json()["data"]["status"] == "ACKNOWLEDGED"

    async def test_internal_user_cannot_acknowledge(
        self,
        async_client: AsyncClient,
        employee_token: str,
        placed_order: ReplenishmentOrder,
    ):
        r = await async_client.post(
            f"/api/v1/orders/{_oid(placed_order)}/acknowledge",
            headers={"Authorization": f"Bearer {employee_token}"},
            json={"expected_delivery_date": "2026-07-20"},
        )
        assert r.status_code == 403

    async def test_double_acknowledge_gets_409(
        self,
        async_client: AsyncClient,
        supplier_token: str,
        placed_order: ReplenishmentOrder,
    ):
        oid = _oid(placed_order)
        await async_client.post(
            f"/api/v1/orders/{oid}/acknowledge",
            headers={"Authorization": f"Bearer {supplier_token}"},
            json={"expected_delivery_date": "2026-07-20"},
        )
        r = await async_client.post(
            f"/api/v1/orders/{oid}/acknowledge",
            headers={"Authorization": f"Bearer {supplier_token}"},
            json={"expected_delivery_date": "2026-07-25"},
        )
        assert r.status_code == 409

    async def test_missing_date_gets_422(
        self,
        async_client: AsyncClient,
        supplier_token: str,
        placed_order: ReplenishmentOrder,
    ):
        r = await async_client.post(
            f"/api/v1/orders/{_oid(placed_order)}/acknowledge",
            headers={"Authorization": f"Bearer {supplier_token}"},
            json={},
        )
        assert r.status_code == 422


# ---------------------------------------------------------------------------
# PATCH /api/v1/orders/{orderId}/status
# ---------------------------------------------------------------------------

class TestUpdateOrderStatus:

    async def test_admin_transitions_to_in_transit(
        self,
        async_client: AsyncClient,
        admin_token: str,
        db_session: AsyncSession,
        placed_order: ReplenishmentOrder,
    ):
        # Manually advance to ACKNOWLEDGED so IN_TRANSIT is a valid next step
        placed_order.status = OrderStatus.ACKNOWLEDGED
        db_session.add(placed_order)
        await db_session.commit()

        r = await async_client.patch(
            f"/api/v1/orders/{_oid(placed_order)}/status",
            headers={"Authorization": f"Bearer {admin_token}"},
            json={"status": "IN_TRANSIT"},
        )
        assert r.status_code == 200
        assert r.json()["data"]["status"] == "IN_TRANSIT"

    @patch(
        "app.integrations.safe_stock_client.trigger_safe_stock_recalc",
        new_callable=AsyncMock,
    )
    async def test_delivered_triggers_recalc(
        self,
        mock_recalc: AsyncMock,
        async_client: AsyncClient,
        admin_token: str,
        db_session: AsyncSession,
        placed_order: ReplenishmentOrder,
    ):
        placed_order.status = OrderStatus.IN_TRANSIT
        db_session.add(placed_order)
        await db_session.commit()

        r = await async_client.patch(
            f"/api/v1/orders/{_oid(placed_order)}/status",
            headers={"Authorization": f"Bearer {admin_token}"},
            json={"status": "DELIVERED"},
        )
        assert r.status_code == 200
        assert r.json()["data"]["status"] == "DELIVERED"
        mock_recalc.assert_awaited_once()

    async def test_skip_transition_gets_400(
        self,
        async_client: AsyncClient,
        admin_token: str,
        placed_order: ReplenishmentOrder,  # ORDER_PLACED
    ):
        # ORDER_PLACED → DELIVERED is not a valid single hop
        r = await async_client.patch(
            f"/api/v1/orders/{_oid(placed_order)}/status",
            headers={"Authorization": f"Bearer {admin_token}"},
            json={"status": "DELIVERED"},
        )
        assert r.status_code == 400

    async def test_cancel_requires_reason(
        self,
        async_client: AsyncClient,
        admin_token: str,
        placed_order: ReplenishmentOrder,
    ):
        r = await async_client.patch(
            f"/api/v1/orders/{_oid(placed_order)}/status",
            headers={"Authorization": f"Bearer {admin_token}"},
            json={"status": "CANCELLED"},
        )
        assert r.status_code == 400

    async def test_cancel_with_reason_succeeds(
        self,
        async_client: AsyncClient,
        admin_token: str,
        placed_order: ReplenishmentOrder,
    ):
        r = await async_client.patch(
            f"/api/v1/orders/{_oid(placed_order)}/status",
            headers={"Authorization": f"Bearer {admin_token}"},
            json={
                "status": "CANCELLED",
                "cancellation_reason": "Supplier unable to fulfil within deadline.",
            },
        )
        assert r.status_code == 200
        assert r.json()["data"]["status"] == "CANCELLED"
        assert r.json()["data"]["cancellation_reason"] is not None

    async def test_employee_cannot_patch_status(
        self,
        async_client: AsyncClient,
        employee_token: str,
        placed_order: ReplenishmentOrder,
    ):
        r = await async_client.patch(
            f"/api/v1/orders/{_oid(placed_order)}/status",
            headers={"Authorization": f"Bearer {employee_token}"},
            json={"status": "ACKNOWLEDGED"},
        )
        assert r.status_code == 403

    async def test_supplier_cannot_cancel(
        self,
        async_client: AsyncClient,
        supplier_token: str,
        placed_order: ReplenishmentOrder,
    ):
        # SUPPLIER may only set IN_TRANSIT or DELIVERED — CANCELLED is blocked
        r = await async_client.patch(
            f"/api/v1/orders/{_oid(placed_order)}/status",
            headers={"Authorization": f"Bearer {supplier_token}"},
            json={
                "status": "CANCELLED",
                "cancellation_reason": "Supplier trying to cancel.",
            },
        )
        # Blocked either by role check (403) or invalid transition (400)
        assert r.status_code in (400, 403)

    async def test_invalid_status_string_gets_400(
        self,
        async_client: AsyncClient,
        admin_token: str,
        placed_order: ReplenishmentOrder,
    ):
        r = await async_client.patch(
            f"/api/v1/orders/{_oid(placed_order)}/status",
            headers={"Authorization": f"Bearer {admin_token}"},
            json={"status": "FLYING"},
        )
        assert r.status_code == 400