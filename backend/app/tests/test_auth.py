import pytest
from fastapi.testclient import TestClient

STAFF_USER = {
    "full_name": "Riya Rebecca",
    "email": "riya@test.com",
    "password": "StrongPass1!",
    "role": "EMPLOYEE"
}


class TestSignup:
    def test_signup_success(self, client: TestClient):
        res = client.post("/auth/signup", json=STAFF_USER)
        assert res.status_code == 201
        data = res.json()
        assert data["email"] == STAFF_USER["email"]
        assert data["role"] == "EMPLOYEE"
        assert "user_id" in data
        assert "password" not in data
        assert "password_hash" not in data

    def test_signup_weak_password(self, client: TestClient):
        res = client.post("/auth/signup", json={**STAFF_USER, "password": "weak"})
        assert res.status_code == 422

    def test_signup_invalid_email(self, client: TestClient):
        res = client.post("/auth/signup", json={**STAFF_USER, "email": "notanemail"})
        assert res.status_code == 422

    def test_signup_duplicate_email(self, client: TestClient):
        client.post("/auth/signup", json=STAFF_USER)
        res = client.post("/auth/signup", json=STAFF_USER)
        assert res.status_code == 409

    def test_signup_admin_without_token(self, client: TestClient):
        res = client.post("/auth/signup", json={**STAFF_USER, "role": "ADMIN"})
        assert res.status_code == 403

    def test_signup_xss_name_rejected(self, client: TestClient):
        res = client.post("/auth/signup", json={**STAFF_USER, "full_name": "<script>alert(1)</script>"})
        assert res.status_code == 422


class TestLogin:
    @pytest.fixture(autouse=True)
    def _register(self, client: TestClient):
        client.post("/auth/signup", json=STAFF_USER)

    def test_login_success(self, client: TestClient):
        res = client.post("/auth/login", json={
            "email": STAFF_USER["email"],
            "password": STAFF_USER["password"]
        })
        assert res.status_code == 200
        data = res.json()
        assert "access_token" in data
        assert "refresh_token" in data
        assert data["token_type"] == "bearer"

    def test_login_wrong_password(self, client: TestClient):
        res = client.post("/auth/login", json={
            "email": STAFF_USER["email"],
            "password": "WrongPass99!"
        })
        assert res.status_code == 401

    def test_login_unknown_email(self, client: TestClient):
        res = client.post("/auth/login", json={
            "email": "nobody@test.com",
            "password": "AnyPass1!"
        })
        assert res.status_code == 401


class TestLogout:
    @pytest.fixture(autouse=True)
    def _tokens(self, client: TestClient):
        client.post("/auth/signup", json=STAFF_USER)
        res = client.post("/auth/login", json={
            "email": STAFF_USER["email"],
            "password": STAFF_USER["password"]
        })
        self.tokens = res.json()
        self.auth_header = {"Authorization": f"Bearer {self.tokens['access_token']}"}

    def test_logout_success(self, client: TestClient):
        res = client.post("/auth/logout",
            json={"access_token": self.tokens["access_token"]},
            headers=self.auth_header
        )
        assert res.status_code == 200

    def test_blacklisted_token_rejected(self, client: TestClient):
        client.post("/auth/logout",
            json={"access_token": self.tokens["access_token"]},
            headers=self.auth_header
        )
        res = client.get("/suppliers", headers=self.auth_header)
        assert res.status_code == 401