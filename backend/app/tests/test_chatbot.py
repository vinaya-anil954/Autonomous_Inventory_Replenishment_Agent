import uuid
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_log_chatbot_message_endpoint():
    payload = {
        "session_id": str(uuid.uuid4()),
        "message_text": "Check warehouse stock levels for product A"
    }
    response = client.post("/chatbot/message", json=payload)
    assert response.status_code == 201
    json_data = response.json()
    assert json_data["success"] is True
    assert json_data["data"]["message_text"] == "Check warehouse stock levels for product A"