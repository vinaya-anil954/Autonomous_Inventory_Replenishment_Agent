from __future__ import annotations
import re
from typing import Literal
from pydantic import BaseModel,EmailStr,Field,field_validator
from uuid import UUID

UserRoleLiteral = Literal["SUPER_ADMIN", "ADMIN", "EMPLOYEE", "SUPPLIER"]
_PASSWORD_POLICY=re.compile(
    r"^(?=.*[a-z])(?=.*[A-Z])(?=.*\d)(?=.*[!@#$%^&*()_+\-=\[\]{};':\"\\|,.<>\/?]).{8,}$"
)
class SignupRequest(BaseModel):
    full_name:str=Field(...,min_length=2,max_length=120)
    email:EmailStr
    password:str=Field(...,min_length=8,max_length=128)
    role: UserRoleLiteral = "EMPLOYEE"
    @field_validator("password")
    @classmethod
    def strong_password(cls,v:str)->str:
        if not _PASSWORD_POLICY.match(v):
            raise ValueError(
               "Password must be ≥ 8 chars and include uppercase, "
                "lowercase, a digit, and a special character." 
            )
        return v
    @field_validator("full_name")
    @classmethod
    def no_script_tags(cls,v:str)->str:
        if re.search(r"<[^>]+>", v):
            raise ValueError("Name must not contatin HTML tags.")
        return v.strip()
class SignupResponse(BaseModel):
    user_id: UUID
    full_name: str
    email: EmailStr
    role: str
    is_active: bool
    model_config = {"from_attributes": True}
class LoginRequest(BaseModel):
    email:EmailStr
    password:str
class RefreshRequest(BaseModel):
    refresh_token:str
class TokenResponse(BaseModel):
    access_token:str
    refresh_token:str
    token_type:str="bearer"
class AccessTokenResponse(BaseModel):
    access_token:str
    token_type:str="bearer"
class LogoutRequest(BaseModel):
    access_token:str
class MessageResponse(BaseModel):
    message:str