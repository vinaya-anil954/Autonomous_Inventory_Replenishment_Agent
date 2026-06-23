# Import Pydantic tools to create validation schemas and set field rules
from pydantic import BaseModel, Field
# Import UUID to validate secure 36-character database primary keys
from uuid import UUID
# Import datetime to handle and validate date/time stamps
from datetime import datetime
# Import tools to make fields optional and build reusable type templates
from typing import Optional, Generic, TypeVar
# Import Enum to create rigid, restricted lists of allowed text options
from enum import Enum

# Create a restricted dropdown list for valid document file formats
class FileTypeEnum(str, Enum):
    PDF = "PDF"
    DOCX = "DOCX"
    TXT = "TXT"

# Create a restricted dropdown list for where the policy rules apply
class ScopeEnum(str, Enum):
    GLOBAL = "GLOBAL"
    CATEGORY = "CATEGORY"
    SUPPLIER = "SUPPLIER"

# Declare a blank type placeholder 'T' to use inside our template wrapper
T = TypeVar('T')

# Build the team's standard API layout wrapper around the blank 'T' slot
class ResponseEnvelope(BaseModel, Generic[T]):
    success: bool  # True means the API call worked, False means it failed (matches core/response.py)
    data: Optional[T] = None  # Holds the actual data package inside slot 'T'
    message: Optional[str] = None  # Holds error text or status alerts if any

# Define the shared, foundational properties that all policies must have
class PolicyDocumentBase(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)  # Required text title between 1 and 255 chars
    file_type: FileTypeEnum  # Forces input to match our strict file format dropdown list
    scope: ScopeEnum  # Forces input to match our strict scope boundaries dropdown list
    scope_ref_id: Optional[UUID] = None  # Optional system key linking to a specific supplier or category
    is_active: bool = True  # Status flag that automatically defaults to True if left out

# Layout used to check incoming data when an admin uploads a new policy
class PolicyDocumentCreate(PolicyDocumentBase):
    pass  # Reuses all base fields exactly as they are without changes

# Layout used to clean and shape policy data going back out to users
class PolicyDocumentResponse(PolicyDocumentBase):
    policy_id: UUID  # Includes the unique identity key made by the database
    uploaded_by: UUID  # Includes the identity key of the admin who added it
    uploaded_at: datetime  # Includes the exact calendar timestamp when it was stored

    # Setup configurations for Pydantic schema behavior
    class Config:
        from_attributes = True  # Allows parsing straight from raw database row objects

# Merges the standard envelope box with your specific policy data layout
class PolicyResponseEnvelope(ResponseEnvelope[PolicyDocumentResponse]):
    pass  # Plugs PolicyDocumentResponse into the placeholder 'T' slot