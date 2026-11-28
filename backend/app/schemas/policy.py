from pydantic import BaseModel, ConfigDict, Field
from typing import List, Optional
from uuid import UUID
from datetime import datetime
from app.schemas.base import ResponseEnvelope

class PolicyDocumentCreate(BaseModel):
    title: str = Field(..., description="Policy document title")
    file_type: str = Field("TXT", description="File type (PDF, DOCX, TXT)")
    scope: str = Field("GLOBAL", description="Policy scope (GLOBAL, CATEGORY, SUPPLIER)")
    scope_ref_id: Optional[UUID] = Field(None, description="Reference ID for scoped policies")
    is_active: bool = Field(True, description="Whether the policy is active")
    category: Optional[str] = Field(None, description="Product category this policy applies to")
    content: Optional[str] = Field(None, description="Policy text content")

class PolicyDocumentResponse(BaseModel):
    policy_id: UUID
    title: str
    file_type: str
    scope: str
    scope_ref_id: Optional[UUID] = None
    is_active: bool
    uploaded_by: UUID
    uploaded_at: datetime
    model_config = ConfigDict(from_attributes=True)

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

# --- RAG Engine Schemas ---

class RAGQueryRequest(BaseModel):
    category: str = Field(..., description="The procurement product category to filter or query against")
    supplier_id: UUID = Field(..., description="The unique identifier of the supplier context")

class PolicyChunkResponse(BaseModel):
    chunk_id: UUID
    text: str
    score: float
    source_policy_id: Optional[UUID] = None
    model_config = ConfigDict(from_attributes=True)

class RAGQueryEnvelope(ResponseEnvelope[List[PolicyChunkResponse]]):
    pass