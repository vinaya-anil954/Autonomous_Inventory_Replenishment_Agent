from pydantic import BaseModel, Field, ConfigDict
from typing import Optional, List
from uuid import UUID
from datetime import datetime

class ChatbotMessageBase(BaseModel):
    session_id: UUID
    message_text: str = Field(..., min_length=1, max_length=2000)

class ChatbotMessageCreate(ChatbotMessageBase):
    pass

class ChatbotMessageResponse(ChatbotMessageBase):
    message_id: UUID
    user_id: UUID
    resolved_intent: Optional[str] = None
    ai_response: str
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)