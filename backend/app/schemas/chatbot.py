from pydantic import BaseModel, Field
from uuid import UUID
from datetime import datetime
from typing import Optional, Generic, TypeVar

T = TypeVar('T')

class ResponseEnvelope(BaseModel, Generic[T]):# Build the team's standard outer API wrapper model around the empty 'T' slot
    flag: bool
    data: Optional[T] = None
    message: Optional[str] = None

class ChatbotMessageBase(BaseModel):# Define the baseline properties that every single chatbot message must include
    session_id: UUID
    message_text: str = Field(..., min_length=1)

class ChatbotMessageCreate(ChatbotMessageBase):# Define the properties required to create a new chatbot message. In this case, it inherits all properties from ChatbotMessageBase, so no additional fields are needed.
    pass

class ChatbotMessageResponse(ChatbotMessageBase):# Define the properties returned in API responses about chatbot messages, including metadata.
    message_id: UUID
    user_id: UUID
    resolved_intent: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True

class ChatbotResponseEnvelope(ResponseEnvelope[ChatbotMessageResponse]):# Build the team's standard outer API wrapper model around the specific 'ChatbotMessageResponse' type for consistent responses.
    pass