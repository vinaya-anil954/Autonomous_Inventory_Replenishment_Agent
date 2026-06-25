from __future__ import annotations
from datetime import datetime
from typing import Optional
from pydantic import BaseModel,EmailStr,Field,field_validator
import re

class SupplierBase(BaseModel):
    name:str=Field(...,min_length=2,max_length=200)
    contact_email:Optional[EmailStr]=None
    contact_phone:Optional[str]=Field(None,max_length=20)
    address:Optional[str]=Field(None,max_length=500)
    lead_time_days:int=Field(None,max_length=500)
    lead_time_days:int=Field(default=7,ge=0,le=365)
    is_active:bool=True 

    @field_validator("name","address")
    @classmethod
    def no_html(cls,v):
        if v and re.search(r"<[^>]+>",v):
            raise ValueError("Field must not contain HTML tags.")
        return v
class SupplierCreate(SupplierBase):
    pass
class SupplierUpdate(BaseModel):
    name:Optional[str]=Field(None,min_length=2,max_length=200)
    contact_email:Optional[EmailStr]=None
    contact_phone:Optional[str]=None
    address:Optional[str]=None
    lead_time_days:Optional[int]=Field(None,ge=0,le=365)
    is_active:Optional[bool]=None
class SupplierResponse(SupplierBase):
    id:int
    created_at:datetime
    updated_at:Optional[datetime]=None
    model_config={"from_attributes":True}
class SupplierListResponse(BaseModel):
    total:int
    items:list[SupplierResponse]