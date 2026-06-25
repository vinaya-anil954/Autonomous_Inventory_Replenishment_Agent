import uuid
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_log_chatbot_message_endpoint():
    payload = {
        "session_id": str(uuid.uuid4()),
        "message": "Check warehouse stock levels for product A"
    }
    response = client.post("/chatbot/message", json=payload)
    assert response.status_code == 201
    json_data = response.json()
    assert json_data["success"] is True
    assert json_data["data"]["message"] == "Check warehouse stock levels for product A"

def test_get_chat_history_endpoint():
    session_id = str(uuid.uuid4())
    response = client.get(f"/chatbot/history/{session_id}")
    assert response.status_code == 200
    json_data = response.json()
    assert json_data["success"] is True
    assert isinstance(json_data["data"], list)