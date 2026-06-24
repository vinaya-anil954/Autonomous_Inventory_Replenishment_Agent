from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_create_policy_endpoint():
    payload = {
        "title": "Return Policy 2026",
        "content": "All items must be returned within 30 days of purchase.",
        "version": "1.0"
    }
    response = client.post("/policies/", json=payload)
    assert response.status_code == 201
    json_data = response.json()
    assert json_data["success"] is True
    assert json_data["data"]["title"] == "Return Policy 2026"

def test_get_all_policies_endpoint():
    response = client.get("/policies/")
    assert response.status_code == 200
    json_data = response.json()
    assert json_data["success"] is True
    assert isinstance(json_data["data"], list)