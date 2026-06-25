from fastapi.testclient import TestClient
from uuid import uuid4
from app.main import app

client = TestClient(app)

def test_create_policy_endpoint():
    payload = {
        "title": "Return Policy 2026",
        "category": "Electronics",
        "content": "All items must be returned within 30 days of purchase."
    }
    response = client.post("/policies/", json=payload)
    assert response.status_code == 201
    json_data = response.json()
    assert json_data["success"] is True
    assert json_data["data"]["title"] == "Return Policy 2026"

def test_get_policy_by_id_endpoint():
    random_uuid = str(uuid4())
    response = client.get(f"/policies/{random_uuid}")
    assert response.status_code == 404
    json_data = response.json()
    assert json_data["success"] is False
    assert json_data["data"] is None

def test_get_all_policies_endpoint():
    response = client.get("/policies/")
    assert response.status_code == 200
    json_data = response.json()
    assert json_data["success"] is True
    assert isinstance(json_data["data"], list)

def test_query_policy_chunks_endpoint():
    payload = {
        "category": "Electronics",
        "supplier_id": str(uuid4())
    }
    response = client.post("/policies/query", json=payload)
    assert response.status_code == 200
    json_data = response.json()
    assert json_data["success"] is True
    assert isinstance(json_data["data"], list)