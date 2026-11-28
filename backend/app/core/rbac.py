"""
rbac.py

RBAC=Role Based Access Control

This file:
1.Extracts user info from JWT token
2.Creates CurrentUser object
3.Checks user roles
4.Blocks unauthorized users
"""

#Future Python type hint support
from __future__ import annotations
#Used for typing
from typing import Sequence 
#FastAPI dependancies and exceptions
from fastapi import Depends,HTTPException,status
import logging

#Reads Authorization:Bearer <token>
from fastapi.security import(
    HTTPAuthorizationCredentials,
    HTTPBearer
)
#Import token decoder from security.py 
from app.core.security import(
    TokenError,
    decode_token
)

logger = logging.getLogger(__name__)

#================================================
#BEARER TOKEN READER
#================================================

#Automatically reads:
#Authorization:Bearer eyJhbG...
#auto_error=True means:
#if token missing->FastAPI returns error automatically
_bearer=HTTPBearer(auto_error=True)
#=================================================
#CURRENT USER CLASS-Stores info about currently logged in user
#=================================================
class CurrentUser:
    def __init__(
        self,
        user_id: str,
        role: str,
        email: str,
        jti: str,
        supplier_id: str = None,
    ) -> None:
        self.user_id = user_id
        self.role = role
        self.email = email
        self.jti = jti
        self.supplier_id = supplier_id

        #Used for printing objects
    def __repr__(self)->str:
        return(
            f"<CurrentUser"
            f"id={self.user_id}"
            f"role={self.role}>"
        )
    #GET CURRENT USER
async def get_current_user(
        #Read bearer token automatically
        credentials: HTTPAuthorizationCredentials
        = Depends(_bearer)
) -> CurrentUser:
    
    """
    Extract token
    Decode token
    Return current User object
    Raise 401 if invalid token
    """

    token = credentials.credentials
    logger.debug("Decoding access token for current user")
    try:
        payload = decode_token(
            token, expected_type="access"
        )
    except TokenError as exc:
        logger.warning("Access token decode failed: %s", exc)
        raise HTTPException(
            status_code=
            status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
            headers={
                "WWW-Authenticate":
                "Bearer"
            },
        ) from exc

    current_user = CurrentUser(
        user_id=payload["sub"],
        role=payload.get("role", ""),
        email=payload.get("email", ""),
        jti=payload.get("jti", ""),
        supplier_id=payload.get("supplier_id", None),
    )
    logger.info("Authenticated current user id=%s role=%s", current_user.user_id, current_user.role)
    return current_user

def require_roles(*allowed_roles: str):
    allowed = set(allowed_roles)

    async def _check(current_user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
        if current_user.role not in allowed:
            logger.warning(
                "Role check failed for user_id=%s role=%s allowed=%s",
                current_user.user_id,
                current_user.role,
                sorted(allowed),
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=(
                    f"Access denied.Required role(s):{sorted(allowed)}."
                    f"Your role:{current_user.role}"
                ),
            )
        logger.debug("Role check passed for user_id=%s", current_user.user_id)
        return current_user

    return _check
require_authenticated=get_current_user
require_super_admin=require_roles("SUPER_ADMIN")
require_admin=require_roles("ADMIN","SUPER_ADMIN")
require_manager=require_roles("MANAGER","ADMIN","SUPER_ADMIN")