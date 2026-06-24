from pydantic import BaseModel, ConfigDict
from typing import Optional, Generic, TypeVar

T = TypeVar('T')

class ResponseEnvelope(BaseModel, Generic[T]):
    success: bool
    data: Optional[T] = None
    message: Optional[str] = None