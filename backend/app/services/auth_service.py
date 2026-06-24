from __future__ import annotations
from sqlalchemy.orm import Session
from fastapi import HTTPException,status

from app.core.security import hash_password,verify_password,create_access_token,create_refresh_token,blacklist_token,decode_token,TokenError
from app.models.user import User,UserRole
from app.schemas.auth import SignupRequest,SignupResponse,LoginRequest,TokenResponse,RefreshRequest,AccessTokenResponse

def signup(db:Session,payload:SignupRequest,requesting_user=None)->SignupResponse:
    #Block SUPER_ADMIN creation entirely
    if payload.role=="SUPER_ADMIN":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="SUPER_ADMIN accounts cannot be created via this endpoint"
        )
#Only SUPER_ADMIN can create ADMIN
    if payload.role=="ADMIN":
        if requesting_user is None or requesting_user.role!="SUPER_ADMIN":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only a SUPER_ADMIN can created ADMIN accounts"
            )
    #Check duplicate email
    existing=db.query(User).filter(User.email==payload.email).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists."
        )
    user=User(
        full_name=payload.full_name,
        email=payload.email,
        username=payload.email,
        password_hash=hash_password(payload.password),
        role=UserRole[payload.role],
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return SignupResponse.model_validate(user)
def login(db:Session,payload:LoginRequest)->TokenResponse:
    user=db.query(User).filter(User.email==payload.email).first()
    dummy_hash = "$2b$12$WwWwWwWwWwWwWwWwWwWwWuWwWwWwWwWwWwWwWwWwWwWwWwWwWwWwWu2"
    stored_hash=user.password_hash  if user else dummy_hash
    if not verify_password(payload.password,stored_hash) or user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is deactivated.",
        )
    return TokenResponse(
        access_token=create_access_token( user.user_id,user.role.value,user.email),
        refresh_token=create_refresh_token( user.user_id),
    )
def refresh_access_token(db:Session,payload:RefreshRequest)->AccessTokenResponse:
    try:
        token_payload=decode_token(payload.refresh_token,expected_type="refresh")
    except TokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid refresh token:{exc}",
        )from exc
    user=db.query(User).filter(User.user_id==token_payload["sub"]).first()
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found or deactivated.",
        )
    blacklist_token(payload.refresh_token)
    return AccessTokenResponse(
        access_token=create_access_token(user.user_id,user.role.value,user.email),
    )
def logout(access_token:str)->None:
        blacklist_token(access_token)
        