import pytest
from fastapi.testclient import TestClient

SUPPLIER_PAYLOAD = {
    "name": "Acme Supplies",
    "contact_email": "contact@acme.com",
    "contact_phone": "1234567890",
    "address": "123 Main St",
    "lead_time_days": 5,
    "is_active": True
}

EMPLOYEE_USER = {
    "full_name": "Test Employee",
    "email": "employee@test.com",
    "password": "StrongPass1!",
    "role": "EMPLOYEE"
}

ADMIN_USER = {
    "full_name": "Test Admin",
    "email": "admin@test.com",
    "password": "StrongPass1!",
    "role": "ADMIN"
}


def _get_token(client, user):
    client.post("/auth/signup", json=user)
    res = client.post("/auth/login", json={
        "email": user["email"],
        "password": user["password"]
    })
    return res.json()["access_token"]


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


class TestListSuppliers:
    def test_authenticated_user_can_list(self, client: TestClient):
        token = _get_token(client, EMPLOYEE_USER)
        res = client.get("/suppliers", headers=_auth(token))
        assert res.status_code == 200
        data = res.json()
        assert "total" in data
        assert "items" in data

    def test_unauthenticated_rejected(self, client: TestClient):
        res = client.get("/suppliers")
        assert res.status_code == 403


class TestCreateSupplier:
    def test_admin_can_create(self, client: TestClient):
        token = _get_token(client, ADMIN_USER)
        res = client.post("/suppliers", json=SUPPLIER_PAYLOAD, headers=_auth(token))
        assert res.status_code == 201
        data = res.json()
        assert data["name"] == SUPPLIER_PAYLOAD["name"]
        assert "id" in data or "supplier_id" in data

    def test_employee_cannot_create(self, client: TestClient):
        token = _get_token(client, EMPLOYEE_USER)
        res = client.post("/suppliers", json=SUPPLIER_PAYLOAD, headers=_auth(token))
        assert res.status_code == 403

    def test_duplicate_name_rejected(self, client: TestClient):
        token = _get_token(client, ADMIN_USER)
        client.post("/suppliers", json=SUPPLIER_PAYLOAD, headers=_auth(token))
        res = client.post("/suppliers", json=SUPPLIER_PAYLOAD, headers=_auth(token))
        assert res.status_code == 409

    def test_xss_name_rejected(self, client: TestClient):
        token = _get_token(client, ADMIN_USER)
        payload = {**SUPPLIER_PAYLOAD, "name": "<script>evil()</script>"}
        res = client.post("/suppliers", json=payload, headers=_auth(token))
        assert res.status_code == 422


class TestGetSupplier:
    @pytest.fixture(autouse=True)
    def _create(self, client: TestClient):
        token = _get_token(client, ADMIN_USER)
        res = client.post("/suppliers", json=SUPPLIER_PAYLOAD, headers=_auth(token))
        self.supplier = res.json()
        self.token = token

    def test_get_existing(self, client: TestClient):
        sid = self.supplier.get("id") or self.supplier.get("supplier_id")
        res = client.get(f"/suppliers/{sid}", headers=_auth(self.token))
        assert res.status_code == 200

    def test_get_nonexistent(self, client: TestClient):
        res = client.get("/suppliers/999999", headers=_auth(self.token))
        assert res.status_code == 404


class TestUpdateSupplier:
    @pytest.fixture(autouse=True)
    def _create(self, client: TestClient):
        token = _get_token(client, ADMIN_USER)
        res = client.post("/suppliers", json=SUPPLIER_PAYLOAD, headers=_auth(token))
        self.supplier = res.json()
        self.token = token

    def test_admin_can_update(self, client: TestClient):
        sid = self.supplier.get("id") or self.supplier.get("supplier_id")
        res = client.patch(
            f"/suppliers/{sid}",
            json={"lead_time_days": 10},
            headers=_auth(self.token)
        )
        assert res.status_code == 200
        assert res.json()["lead_time_days"] == 10

    def test_employee_cannot_update(self, client: TestClient):
        token = _get_token(client, EMPLOYEE_USER)
        sid = self.supplier.get("id") or self.supplier.get("supplier_id")
        res = client.patch(
            f"/suppliers/{sid}",
            json={"lead_time_days": 10},
            headers=_auth(token)
        )
        assert res.status_code == 403


class TestDeleteSupplier:
    @pytest.fixture(autouse=True)
    def _create(self, client: TestClient):
        token = _get_token(client, ADMIN_USER)
        res = client.post("/suppliers", json=SUPPLIER_PAYLOAD, headers=_auth(token))
        self.supplier = res.json()
        self.token = token

    def test_admin_can_delete(self, client: TestClient):
        sid = self.supplier.get("id") or self.supplier.get("supplier_id")
        res = client.delete(f"/suppliers/{sid}", headers=_auth(self.token))
        assert res.status_code == 204

    def test_employee_cannot_delete(self, client: TestClient):
        token = _get_token(client, EMPLOYEE_USER)
        sid = self.supplier.get("id") or self.supplier.get("supplier_id")
        res = client.delete(f"/suppliers/{sid}", headers=_auth(token))
        assert res.status_code == 403

    def test_delete_nonexistent(self, client: TestClient):
        res = client.delete("/suppliers/999999", headers=_auth(self.token))
        assert res.status_code == 404