from __future__ import annotations
import logging
from typing import Optional
from fastapi import APIRouter,Depends,status
from fastapi.security import HTTPAuthorizationCredentials,HTTPBearer
from sqlalchemy.orm import Session

from app.core.rbac import get_current_user,CurrentUser
from app.core.security import decode_token,TokenError
from app.database import get_db
from app.schemas.auth import (
    SignupRequest,SignupResponse,
    LoginRequest,TokenResponse,
    RefreshRequest,AccessTokenResponse,
    LogoutRequest,MessageResponse,
)
from app.services import auth_service

logger = logging.getLogger(__name__)
router=APIRouter(prefix="/auth",tags=["Auth"])
_optional_bearer=HTTPBearer(auto_error=False)
async def _optional_current_user(
        credentials:Optional[HTTPAuthorizationCredentials]=Depends(_optional_bearer),)->Optional[CurrentUser]:
    if credentials is None:
        return None
    try:
        payload=decode_token(credentials.credentials,expected_type="access")
        return CurrentUser(
            user_id=int(payload["sub"]),
            role=payload.get("role",""),
            email=payload.get("email",""),
            jti=payload.get("jti",""),
        )
    except TokenError:
        return None
@router.post("/signup",response_model=SignupResponse,status_code=201)
def signup(
    payload:SignupRequest,
    db:Session=Depends(get_db),
    requesting_user:Optional[CurrentUser]=Depends(_optional_current_user),
):
    logger.info("Signup request for email=%s role=%s", payload.email, payload.role)
    return auth_service.signup(db,payload,requesting_user)

@router.post("/login",response_model=TokenResponse)
def login(payload:LoginRequest,db:Session=Depends(get_db)):
    logger.info("Login request for email=%s", payload.email)
    return auth_service.login(db,payload)
@router.post("/refresh",response_model=AccessTokenResponse)
def refresh(payload:RefreshRequest,db:Session=Depends(get_db)):
    logger.info("Refresh token request")
    return auth_service.refresh_access_token(db,payload)

@router.post("/logout",response_model=MessageResponse)
def logout(
    payload:LogoutRequest,
    _:CurrentUser=Depends(get_current_user),
):
    logger.info("Logout request")
    auth_service.logout(payload.access_token)
    return MessageResponse(message="Successfully logged out.")