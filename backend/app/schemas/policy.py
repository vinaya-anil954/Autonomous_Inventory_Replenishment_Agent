from pydantic import BaseModel, Field #to create validaton schemas and set field tools 
from uuid import UUID #to validate secure 36-character database primary keys
from datetime import datetime #to handle and validate date/time stamps
from typing import Optional, Generic, TypeVar #to make fields optional and build reusable type templates
from enum import Enum 

class FileTypeEnum(str, Enum): #dropdown list for valid document file formats
    PDF = "PDF"
    DOCX = "DOCX"
    TXT = "TXT"

class ScopeEnum(str, Enum): #dropdown list for where the policy rules apply
    GLOBAL = "GLOBAL"
    CATEGORY = "CATEGORY"
    SUPPLIER = "SUPPLIER"

T = TypeVar('T') #blank type placeholder 'T' to use inside our template wrapper

class ResponseEnvelope(BaseModel, Generic[T]):# Build the team's standard API layout wrapper around the blank 'T' slot
    flag: bool
    data: Optional[T] = None
    message: Optional[str] = None

class PolicyDocumentBase(BaseModel):#Define the shared, foundational properties that all policies must have
    title: str = Field(..., min_length=1, max_length=255)
    file_type: FileTypeEnum
    scope: ScopeEnum
    scope_ref_id: Optional[UUID] = None
    is_active: bool = True

class PolicyDocumentCreate(PolicyDocumentBase):# Fields required for creating a new policy document.
    pass

class PolicyDocumentResponse(PolicyDocumentBase):# Fields returned in API responses about policy documents, including metadata.
    policy_id: UUID
    uploaded_by: UUID
    uploaded_at: datetime

    class Config:
        from_attributes = True

class PolicyResponseEnvelope(ResponseEnvelope[PolicyDocumentResponse]):# Build the team's standard API layout wrapper around the specific 'PolicyDocumentResponse' type for consistent responses.
    pass