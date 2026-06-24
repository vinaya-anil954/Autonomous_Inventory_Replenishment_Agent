from pydantic import BaseModel, ConfigDict
from typing import List, Optional
from uuid import UUID
from datetime import datetime
from app.schemas.base import ResponseEnvelope

class PolicyUploadResponse(BaseModel):
    policy_id: UUID
    filename: str
    scope: str
    chunks_indexed: int
    uploaded_at: datetime
    model_config = ConfigDict(from_attributes=True)

class PolicyListItem(BaseModel):
    policy_id: UUID
    filename: str
    scope: str
    chunks_indexed: int
    uploaded_by: UUID
    uploaded_at: datetime
    model_config = ConfigDict(from_attributes=True)

class PaginatedPolicyResponse(BaseModel):
    total_elements: int
    content: List[PolicyListItem]

# Envelope wrappers
class PolicyUploadEnvelope(ResponseEnvelope[PolicyUploadResponse]):
    pass

class PaginatedPolicyEnvelope(ResponseEnvelope[PaginatedPolicyResponse]):
    pass