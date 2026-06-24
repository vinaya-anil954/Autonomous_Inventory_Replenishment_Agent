# Import Pydantic tools to build data validation schemas and apply structural constraints
from pydantic import BaseModel, Field
# Import UUID to ensure tracking IDs follow standard 36-character format
from uuid import UUID
# Import datetime to manage and validate date/time stamps for chat tracking
from datetime import datetime
# Import tools to handle missing values and create flexible type wrapper templates
from typing import Optional, Generic, TypeVar

# Declare a generic placeholder 'T' to represent our changing inner data package
T = TypeVar('T')

# Build the team's standard outer API wrapper model around the empty 'T' slot
class ResponseEnvelope(BaseModel, Generic[T]):
    success: bool  # True means operation succeeded, False means something failed (matches core/response.py)
    data: Optional[T] = None  # Holds the main data package matching our placeholder 'T'
    message: Optional[str] = None  # Holds system alert messages or error explanations

# Define the baseline properties that every single chatbot message must include
class ChatbotMessageBase(BaseModel):
    session_id: UUID  # The unique key tying this message to an ongoing conversation session
    message_text: str = Field(..., min_length=1)  # The actual user message, cannot be left empty

# Schema used to validate data arriving from a user typing into the chatbot
class ChatbotMessageCreate(ChatbotMessageBase):
    pass  # Reuses all base fields exactly as they are without changes

# Schema used to shape and clean message details being retrieved from the database
class ChatbotMessageResponse(ChatbotMessageBase):
    message_id: UUID  # Unique tracking identity code for this specific row message
    user_id: UUID  # Unique identity code of the logged-in user who sent it
    resolved_intent: Optional[str] = None  # What the AI thought the user wanted to do, can be empty
    created_at: datetime  # The exact automated date/time stamp when it hit the database
    model_config = {"from_attributes": True}
    

    # Configuration subclass to modify Pydantic behavior settings
    class Config:
        from_attributes = True  # Allows schema to parse fields directly from raw database row objects

# Blends our standard envelope container with your specific chatbot response layout
class ChatbotResponseEnvelope(ResponseEnvelope[ChatbotMessageResponse]):
    pass  # Places ChatbotMessageResponse safely into the template placeholder 'T' slot