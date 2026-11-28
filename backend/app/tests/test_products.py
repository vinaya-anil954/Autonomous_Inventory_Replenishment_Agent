# =============================================================================
# tests/test_products.py  —  Member 2
#
# WHAT IS THIS FILE?
# Tests for your 3 product endpoints:
#   POST /api/v1/products          → create a product
#   GET  /api/v1/products          → list products (with filters)
#   PUT  /api/v1/products/{skuId}  → update a product
#
# HOW TO READ THESE TESTS:
# Each test function starts with "test_" — that's how pytest finds them.
# Every test does 3 things:
#   1. ARRANGE  → set up the data needed
#   2. ACT      → call the API endpoint using `client`
#   3. ASSERT   → check the response is what you expected
#
# The fixtures (client, sample_supplier, sample_product) come from conftest.py.
# You don't import them — pytest injects them automatically.
#
# HOW TO RUN:
#   cd backend
#   pytest app/tests/test_products.py -v
#
# -v means "verbose" — shows each test name and pass/fail
# =============================================================================

import uuid
import pytest


@pytest.fixture(autouse=True)
def authenticate_client(client, super_admin_token):
    client.headers["Authorization"] = f"Bearer {super_admin_token}"


# =============================================================================
# POST /api/v1/products — CREATE PRODUCT TESTS
# =============================================================================

class TestCreateProduct:
    """All tests for POST /api/v1/products"""

    def test_create_product_success(self, client, sample_supplier):
        """
        HAPPY PATH: Send valid data → should get 201 Created back.
        Checks that all the fields we sent come back in the response.
        """
        # ARRANGE — build the request body
        payload = {
            "name": "Basmati Rice 5kg",
            "sku": "GRC-1001",
            "category": "GROCERY",
            "supplier_id": str(sample_supplier.supplier_id),
            "initial_stock": 200,
            "unit_price": 12.50,
            "unit_of_measure": "KG",
        }

        # ACT — call the endpoint
        response = client.post("/api/v1/products/", json=payload)

        # ASSERT — check the response
        assert response.status_code == 201

        body = response.json()
        assert body["success"] is True          # standard envelope flag
        assert body["data"] is not None

        data = body["data"]
        assert data["sku"] == "GRC-1001"
        assert data["name"] == "Basmati Rice 5kg"
        assert data["category"] == "GROCERY"
        assert data["initial_stock"] == 200
        assert "sku_id" in data                 # auto-generated UUID should be returned

    def test_create_product_with_safe_stock_override(self, client, sample_supplier):
        """
        When safe_stock_override is provided, it should be set as the company override
        and override_active should be True in the inventory row.
        """
        payload = {
            "name": "Sunflower Oil 1L",
            "sku": "GRC-1002",
            "category": "GROCERY",
            "supplier_id": str(sample_supplier.supplier_id),
            "initial_stock": 100,
            "unit_price": 85.00,
            "unit_of_measure": "LITRE",
            "safe_stock_override": 30,          # ← providing a manual safe stock
        }

        response = client.post("/api/v1/products/", json=payload)

        assert response.status_code == 201
        body = response.json()
        assert body["success"] is True
        assert body["data"]["sku"] == "GRC-1002"

    def test_create_product_duplicate_sku_returns_409(self, client, sample_supplier, sample_product):
        """
        DUPLICATE SKU: Try to create a product with a SKU that already exists.
        Should return 409 Conflict.
        sample_product fixture already has SKU "GRC-1001" in the DB.
        """
        payload = {
            "name": "Different Product Same SKU",
            "sku": "GRC-1001",                  # ← same SKU as sample_product
            "category": "GROCERY",
            "supplier_id": str(sample_supplier.supplier_id),
            "initial_stock": 50,
            "unit_price": 10.00,
            "unit_of_measure": "KG",
        }

        response = client.post("/api/v1/products/", json=payload)

        # Should be rejected because SKU already exists
        assert response.status_code == 409
        body = response.json()
        assert body["success"] is False
        assert "SKU" in body["message"] or "already exists" in body["message"]

    def test_create_product_supplier_not_found_returns_404(self, client):
        """
        INVALID SUPPLIER: Try to create a product with a supplierId that doesn't exist.
        Should return 404 Not Found.
        """
        payload = {
            "name": "Mystery Product",
            "sku": "GRC-9999",
            "category": "GROCERY",
            "supplier_id": str(uuid.uuid4()),   # ← random UUID that doesn't exist
            "initial_stock": 10,
            "unit_price": 5.00,
            "unit_of_measure": "UNIT",
        }

        response = client.post("/api/v1/products/", json=payload)

        assert response.status_code == 404
        body = response.json()
        assert body["success"] is False

    def test_create_product_negative_stock_rejected(self, client, sample_supplier):
        """
        VALIDATION: initial_stock cannot be negative.
        Pydantic schema has ge=0 so FastAPI should return 422 automatically.
        """
        payload = {
            "name": "Bad Stock Product",
            "sku": "GRC-8888",
            "category": "GROCERY",
            "supplier_id": str(sample_supplier.supplier_id),
            "initial_stock": -10,               # ← negative — should be rejected
            "unit_price": 5.00,
            "unit_of_measure": "KG",
        }

        response = client.post("/api/v1/products/", json=payload)

        # FastAPI auto-rejects this because schema has Field(ge=0)
        assert response.status_code == 422

    def test_create_product_invalid_category_rejected(self, client, sample_supplier):
        """
        VALIDATION: category must be one of the 7 valid values.
        Sending "FOOD" (not in the enum) should return 422.
        """
        payload = {
            "name": "Bad Category Product",
            "sku": "GRC-7777",
            "category": "FOOD",                 # ← not a valid category
            "supplier_id": str(sample_supplier.supplier_id),
            "initial_stock": 50,
            "unit_price": 5.00,
            "unit_of_measure": "KG",
        }

        response = client.post("/api/v1/products/", json=payload)

        assert response.status_code == 422

    def test_create_product_missing_required_field_rejected(self, client, sample_supplier):
        """
        VALIDATION: Sending a body without the required 'name' field.
        FastAPI should auto-reject with 422.
        """
        payload = {
            # name is missing on purpose
            "sku": "GRC-6666",
            "category": "GROCERY",
            "supplier_id": str(sample_supplier.supplier_id),
            "initial_stock": 50,
            "unit_price": 5.00,
            "unit_of_measure": "KG",
        }

        response = client.post("/api/v1/products/", json=payload)

        assert response.status_code == 422

    def test_create_product_zero_price_rejected(self, client, sample_supplier):
        """
        VALIDATION: unit_price must be > 0 (schema has gt=0).
        Sending 0 should be rejected with 422.
        """
        payload = {
            "name": "Free Product",
            "sku": "GRC-5555",
            "category": "GROCERY",
            "supplier_id": str(sample_supplier.supplier_id),
            "initial_stock": 10,
            "unit_price": 0,                    # ← zero price not allowed
            "unit_of_measure": "KG",
        }

        response = client.post("/api/v1/products/", json=payload)

        assert response.status_code == 422


# =============================================================================
# GET /api/v1/products — LIST PRODUCTS TESTS
# =============================================================================

class TestGetProducts:
    """All tests for GET /api/v1/products"""

    def test_get_products_returns_list(self, client, sample_product):
        """
        HAPPY PATH: DB has one product → response should have 1 item in content.
        """
        response = client.get("/api/v1/products/")

        assert response.status_code == 200
        body = response.json()
        assert body["success"] is True

        data = body["data"]
        assert "content" in data
        assert "total_elements" in data
        assert data["total_elements"] >= 1
        assert len(data["content"]) >= 1

    def test_get_products_empty_db_returns_empty_list(self, client):
        """
        EMPTY DB: No products in DB → should return empty list, not an error.
        """
        response = client.get("/api/v1/products/")

        assert response.status_code == 200
        body = response.json()
        assert body["success"] is True
        assert body["data"]["total_elements"] == 0
        assert body["data"]["content"] == []

    def test_get_products_filter_by_category(self, client, sample_product):
        """
        FILTER: Filter by category=GROCERY → should only return GROCERY products.
        """
        response = client.get("/api/v1/products/?category=GROCERY")

        assert response.status_code == 200
        body = response.json()
        assert body["success"] is True

        # Every product in the result must be GROCERY
        for item in body["data"]["content"]:
            assert item["category"] == "GROCERY"

    def test_get_products_filter_category_no_match(self, client, sample_product):
        """
        FILTER: Filter by a category that no product belongs to.
        Should return empty list — not an error.
        sample_product is GROCERY, so ELECTRONICS should return nothing.
        """
        response = client.get("/api/v1/products/?category=ELECTRONICS")

        assert response.status_code == 200
        body = response.json()
        assert body["data"]["total_elements"] == 0

    def test_get_products_search_by_name(self, client, sample_product):
        """
        SEARCH: Search for "Basmati" → should find the sample product.
        """
        response = client.get("/api/v1/products/?search=Basmati")

        assert response.status_code == 200
        body = response.json()
        assert body["data"]["total_elements"] >= 1

    def test_get_products_search_no_match(self, client, sample_product):
        """
        SEARCH: Search for something that doesn't exist → empty list.
        """
        response = client.get("/api/v1/products/?search=XYZNOTEXIST")

        assert response.status_code == 200
        body = response.json()
        assert body["data"]["total_elements"] == 0

    def test_get_products_pagination(self, client, sample_product):
        """
        PAGINATION: page=0 and size=10 should work without errors.
        """
        response = client.get("/api/v1/products/?page=0&size=10")

        assert response.status_code == 200
        body = response.json()
        assert body["data"]["page"] == 0
        assert body["data"]["size"] == 10

    def test_get_products_invalid_page_size_rejected(self, client):
        """
        VALIDATION: size=0 should be rejected (schema has ge=1).
        """
        response = client.get("/api/v1/products/?size=0")

        assert response.status_code == 422


# =============================================================================
# PUT /api/v1/products/{skuId} — UPDATE PRODUCT TESTS
# =============================================================================

class TestUpdateProduct:
    """All tests for PUT /api/v1/products/{skuId}"""

    def test_update_product_success(self, client, sample_product, sample_supplier):
        """
        HAPPY PATH: Update the name and price of an existing product.
        """
        sku_id = str(sample_product["sku"].sku_id)

        payload = {
            "name": "Premium Basmati Rice 5kg",   # ← changed name
            "category": "GROCERY",
            "supplier_id": str(sample_supplier.supplier_id),
            "unit_price": 15.00,                   # ← changed price
            "unit_of_measure": "KG",
        }

        response = client.put(f"/api/v1/products/{sku_id}", json=payload)

        assert response.status_code == 200
        body = response.json()
        assert body["success"] is True

    def test_update_product_not_found_returns_404(self, client, sample_supplier):
        """
        NOT FOUND: Try to update a product that doesn't exist.
        Should return 404.
        """
        fake_id = str(uuid.uuid4())   # random UUID — won't exist in DB

        payload = {
            "name": "Ghost Product",
            "category": "GROCERY",
            "supplier_id": str(sample_supplier.supplier_id),
            "unit_price": 10.00,
            "unit_of_measure": "KG",
        }

        response = client.put(f"/api/v1/products/{fake_id}", json=payload)

        assert response.status_code == 404
        body = response.json()
        assert body["success"] is False

    def test_update_product_invalid_supplier_returns_404(self, client, sample_product):
        """
        INVALID SUPPLIER: Try to update a product with a supplierId that doesn't exist.
        """
        sku_id = str(sample_product["sku"].sku_id)

        payload = {
            "name": "Updated Name",
            "category": "GROCERY",
            "supplier_id": str(uuid.uuid4()),      # ← random supplier that doesn't exist
            "unit_price": 10.00,
            "unit_of_measure": "KG",
        }

        response = client.put(f"/api/v1/products/{sku_id}", json=payload)

        assert response.status_code == 404

    def test_update_product_with_safe_stock_override(self, client, sample_product, sample_supplier):
        """
        OVERRIDE: Update a product and set a safe stock override.
        """
        sku_id = str(sample_product["sku"].sku_id)

        payload = {
            "name": "Basmati Rice 5kg",
            "category": "GROCERY",
            "supplier_id": str(sample_supplier.supplier_id),
            "unit_price": 12.50,
            "unit_of_measure": "KG",
            "safe_stock_override": 75,             # ← setting manual safe stock
        }

        response = client.put(f"/api/v1/products/{sku_id}", json=payload)

        assert response.status_code == 200
        assert response.json()["success"] is True

    def test_update_product_zero_price_rejected(self, client, sample_product, sample_supplier):
        """
        VALIDATION: unit_price must be > 0.
        """
        sku_id = str(sample_product["sku"].sku_id)

        payload = {
            "name": "Free Rice",
            "category": "GROCERY",
            "supplier_id": str(sample_supplier.supplier_id),
            "unit_price": 0,                       # ← should be rejected
            "unit_of_measure": "KG",
        }

        response = client.put(f"/api/v1/products/{sku_id}", json=payload)

        assert response.status_code == 422