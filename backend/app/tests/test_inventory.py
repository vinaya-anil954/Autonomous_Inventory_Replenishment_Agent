# =============================================================================
# tests/test_inventory.py  —  Member 2
#
# WHAT IS THIS FILE?
# Tests for your 2 inventory endpoints:
#   GET /api/v1/inventory/{skuId}          → get stock level + demand info
#   PUT /api/v1/inventory/{skuId}/adjust   → manual stock adjustment
#
# HOW TO RUN:
#   cd backend
#   pytest app/tests/test_inventory.py -v
#
# Run BOTH test files together:
#   pytest app/tests/test_products.py app/tests/test_inventory.py -v
# =============================================================================

import uuid
import pytest


@pytest.fixture(autouse=True)
def authenticate_client(client, super_admin_token):
    client.headers["Authorization"] = f"Bearer {super_admin_token}"


# =============================================================================
# GET /api/v1/inventory/{skuId} — GET INVENTORY TESTS
# =============================================================================

class TestGetInventory:
    """All tests for GET /api/v1/inventory/{skuId}"""

    def test_get_inventory_success(self, client, sample_product):
        """
        HAPPY PATH: Get inventory for a product that exists.
        Should return all the stock fields.
        """
        sku_id = str(sample_product["sku"].sku_id)

        response = client.get(f"/api/v1/inventory/{sku_id}")

        assert response.status_code == 200

        body = response.json()
        assert body["success"] is True
        assert body["data"] is not None

        data = body["data"]
        # Check all required fields are present
        assert "sku_id" in data
        assert "current_stock" in data
        assert "stock_status" in data
        assert "override_active" in data

    def test_get_inventory_correct_stock_value(self, client, sample_product):
        """
        VALUE CHECK: The returned current_stock should match what we put in the DB.
        sample_product fixture sets current_stock = 200.
        """
        sku_id = str(sample_product["sku"].sku_id)

        response = client.get(f"/api/v1/inventory/{sku_id}")

        assert response.status_code == 200
        data = response.json()["data"]
        assert data["current_stock"] == 200     # matches what conftest set

    def test_get_inventory_stock_status_healthy(self, client, sample_product):
        """
        STOCK STATUS: sample_product has current_stock=200 and system_safe_stock=50.
        200 > 50 so status should be HEALTHY.
        """
        sku_id = str(sample_product["sku"].sku_id)

        response = client.get(f"/api/v1/inventory/{sku_id}")

        data = response.json()["data"]
        assert data["stock_status"] == "HEALTHY"

    def test_get_inventory_stock_status_at_risk(self, client, db, sample_supplier):
        """
        AT RISK: Create a product where current_stock < system_safe_stock.
        Status should be AT_RISK.
        """
        from app.models.product import Product
        from app.models.sku_master import SKUMaster
        from app.models.inventory import Inventory

        # Create a low-stock product directly in the DB
        product = Product(
            product_id=uuid.uuid4(),
            code="Low Stock Item",
            category="ELECTRONICS",
            supplier_id=sample_supplier.supplier_id,
            is_active=True,
        )
        db.add(product)
        db.flush()

        sku = SKUMaster(
            sku_id=uuid.uuid4(),
            product_id=product.product_id,
            sku_code="ELC-LOW-001",
            unit_price=999.00,
            unit_of_measure="UNIT",
        )
        db.add(sku)
        db.flush()

        inventory = Inventory(
            inventory_id=uuid.uuid4(),
            sku_id=sku.sku_id,
            current_stock=5,          # ← very low stock
            system_safe_stock=50,     # ← safe stock is 50, but we only have 5
            override_active=False,
            pending_order_qty=0,
        )
        db.add(inventory)
        db.commit()

        response = client.get(f"/api/v1/inventory/{sku.sku_id}")

        assert response.status_code == 200
        data = response.json()["data"]
        assert data["stock_status"] == "AT_RISK"    # 5 < 50 so AT_RISK

    def test_get_inventory_override_active(self, client, db, sample_supplier):
        """
        OVERRIDE: When override_active=True, effective_safe_stock should be
        the company override value, NOT the system-calculated value.
        """
        from app.models.product import Product
        from app.models.sku_master import SKUMaster
        from app.models.inventory import Inventory

        product = Product(
            product_id=uuid.uuid4(),
            code="Override Product",
            category="HOUSEHOLD",
            supplier_id=sample_supplier.supplier_id,
            is_active=True,
        )
        db.add(product)
        db.flush()

        sku = SKUMaster(
            sku_id=uuid.uuid4(),
            product_id=product.product_id,
            sku_code="HH-OVR-001",
            unit_price=25.00,
            unit_of_measure="UNIT",
        )
        db.add(sku)
        db.flush()

        inventory = Inventory(
            inventory_id=uuid.uuid4(),
            sku_id=sku.sku_id,
            current_stock=100,
            system_safe_stock=30,                   # system says 30
            company_override_safe_stock=60,          # company override says 60
            override_active=True,                    # ← override is ON
            pending_order_qty=0,
        )
        db.add(inventory)
        db.commit()

        response = client.get(f"/api/v1/inventory/{sku.sku_id}")

        assert response.status_code == 200
        data = response.json()["data"]
        assert data["override_active"] is True
        # effective should be company override (60), not system (30)
        assert data["effective_safe_stock"] == 60

    def test_get_inventory_not_found_returns_404(self, client):
        """
        NOT FOUND: Request inventory for a SKU that doesn't exist.
        Should return 404.
        """
        fake_sku_id = str(uuid.uuid4())

        response = client.get(f"/api/v1/inventory/{fake_sku_id}")

        assert response.status_code == 404
        body = response.json()
        assert body["success"] is False

    def test_get_inventory_no_demand_trend_returns_nulls(self, client, sample_product):
        """
        NO DEMAND DATA: demand_trend table is empty for this product
        (agent hasn't run yet). avg_daily_demand and forecasted fields
        should be null — not an error.
        """
        sku_id = str(sample_product["sku"].sku_id)

        response = client.get(f"/api/v1/inventory/{sku_id}")

        assert response.status_code == 200
        data = response.json()["data"]
        # These come from demand_trend — if no data exists, should be null
        assert data["average_daily_demand"] is None
        assert data["forecasted_demand_next_week"] is None


# =============================================================================
# PUT /api/v1/inventory/{skuId}/adjust — STOCK ADJUSTMENT TESTS
# =============================================================================

class TestAdjustStock:
    """All tests for PUT /api/v1/inventory/{skuId}/adjust"""

    def test_adjust_stock_add_success(self, client, sample_product):
        """
        HAPPY PATH (ADD): Add 50 units to stock.
        sample_product starts with current_stock=200.
        After adjustment: 200 + 50 = 250.
        """
        sku_id = str(sample_product["sku"].sku_id)

        payload = {
            "adjustment_qty": 50,           # ← positive = add stock
            "reason": "New shipment received",
            "adjusted_by": "admin-user-01",
        }

        response = client.put(f"/api/v1/inventory/{sku_id}/adjust", json=payload)

        assert response.status_code == 200
        body = response.json()
        assert body["success"] is True

        data = body["data"]
        assert data["previous_stock"] == 200
        assert data["adjustment"] == 50
        assert data["new_stock"] == 250

    def test_adjust_stock_remove_success(self, client, sample_product):
        """
        HAPPY PATH (REMOVE): Remove 30 units from stock.
        sample_product starts with current_stock=200.
        After adjustment: 200 - 30 = 170.
        """
        sku_id = str(sample_product["sku"].sku_id)

        payload = {
            "adjustment_qty": -30,          # ← negative = remove stock
            "reason": "Damaged goods write-off",
            "adjusted_by": "admin-user-01",
        }

        response = client.put(f"/api/v1/inventory/{sku_id}/adjust", json=payload)

        assert response.status_code == 200
        data = response.json()["data"]
        assert data["previous_stock"] == 200
        assert data["adjustment"] == -30
        assert data["new_stock"] == 170

    def test_adjust_stock_would_go_negative_rejected(self, client, sample_product):
        """
        NEGATIVE STOCK: Try to remove more than what's in stock.
        sample_product has 200 units. Removing 300 would give -100.
        Should return 400 Bad Request.
        """
        sku_id = str(sample_product["sku"].sku_id)

        payload = {
            "adjustment_qty": -300,         # ← more than what's in stock
            "reason": "Testing negative",
            "adjusted_by": "admin-user-01",
        }

        response = client.put(f"/api/v1/inventory/{sku_id}/adjust", json=payload)

        assert response.status_code == 400
        body = response.json()
        assert body["success"] is False
        assert "zero" in body["message"].lower() or "negative" in body["message"].lower()

    def test_adjust_stock_exact_zero_result_allowed(self, client, sample_product):
        """
        EDGE CASE: Remove EXACTLY the current stock amount → new stock = 0.
        This should be ALLOWED (zero is valid, only negative is blocked).
        sample_product has 200. Remove 200 → 0.
        """
        sku_id = str(sample_product["sku"].sku_id)

        payload = {
            "adjustment_qty": -200,         # ← remove all stock
            "reason": "Full stock transfer",
            "adjusted_by": "admin-user-01",
        }

        response = client.put(f"/api/v1/inventory/{sku_id}/adjust", json=payload)

        assert response.status_code == 200
        data = response.json()["data"]
        assert data["new_stock"] == 0       # zero is allowed

    def test_adjust_stock_zero_qty_rejected(self, client, sample_product):
        """
        VALIDATION: adjustment_qty cannot be zero (schema has ne=0).
        FastAPI should auto-reject with 422.
        """
        sku_id = str(sample_product["sku"].sku_id)

        payload = {
            "adjustment_qty": 0,            # ← zero not allowed
            "reason": "Nothing",
            "adjusted_by": "admin-user-01",
        }

        response = client.put(f"/api/v1/inventory/{sku_id}/adjust", json=payload)

        assert response.status_code == 422

    def test_adjust_stock_missing_reason_rejected(self, client, sample_product):
        """
        VALIDATION: reason is required. Omitting it should return 422.
        """
        sku_id = str(sample_product["sku"].sku_id)

        payload = {
            "adjustment_qty": 10,
            # reason is missing on purpose
            "adjusted_by": "admin-user-01",
        }

        response = client.put(f"/api/v1/inventory/{sku_id}/adjust", json=payload)

        assert response.status_code == 422

    def test_adjust_stock_not_found_returns_404(self, client):
        """
        NOT FOUND: Try to adjust stock for a SKU that doesn't exist.
        Should return 404.
        """
        fake_sku_id = str(uuid.uuid4())

        payload = {
            "adjustment_qty": 10,
            "reason": "Testing",
            "adjusted_by": "admin-user-01",
        }

        response = client.put(f"/api/v1/inventory/{fake_sku_id}/adjust", json=payload)

        assert response.status_code == 404
        body = response.json()
        assert body["success"] is False

    def test_adjust_stock_audit_log_written(self, client, sample_product, db):
        """
        AUDIT LOG: After a stock adjustment, a record must exist in audit_log.
        This verifies the audit trail is working.
        """
        from app.models.audit_log import AuditLog

        sku_id = str(sample_product["sku"].sku_id)

        payload = {
            "adjustment_qty": 25,
            "reason": "Audit log test",
            "adjusted_by": "admin-user-01",
        }

        response = client.put(f"/api/v1/inventory/{sku_id}/adjust", json=payload)
        assert response.status_code == 200

        # Check that an audit log entry was created in the DB
        log = db.query(AuditLog).filter(
            AuditLog.field_changed == "current_stock"
        ).first()

        assert log is not None
        assert log.old_value == "200"       # was 200 before
        assert log.new_value == "225"       # 200 + 25 = 225