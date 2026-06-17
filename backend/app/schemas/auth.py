from pydantic import BaseModel,EmailStr
class SignupRequest(BaseModel):
    username:str
    email:EmailStr
    password:str
    full_name:str
    role:str="EMPLOYEE"
class LoginRequest(BaseModel):
    email:EmailStr
    password:str
class RefreshRequest(BaseModel):
    refresh_token:str
class TokenResponse(BaseModel)
    access_token:str
    refresh_token:str
    token_type:str="bearer"