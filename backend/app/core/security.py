"""
core/security.py — Member 1
JWT issuing / verifying + bcrypt password hashing.
All other modules import from here; never import jose/bcrypt directly elsewhere.
"""

from __future__ import annotations

import logging
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

import bcrypt
from jose import JWTError, jwt

from app.config import settings

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES: int = 8 * 60        # 8 hours
REFRESH_TOKEN_EXPIRE_MINUTES: int = 7 * 24 * 60  # 7 days

# In-memory blacklist for invalidated JWTs (replace with Redis in production)
_token_blacklist: set[str] = set()


# ---------------------------------------------------------------------------
# Password helpers
# ---------------------------------------------------------------------------

def hash_password(plain: str) -> str:
    """Hash a plain-text password with bcrypt (cost factor 12)."""
    salt = bcrypt.gensalt(rounds=12)
    return bcrypt.hashpw(plain.encode(), salt).decode()


def verify_password(plain: str, hashed: str) -> bool:
    """Return True if *plain* matches the stored *hashed* password."""
    return bcrypt.checkpw(plain.encode(), hashed.encode())


# ---------------------------------------------------------------------------
# Token creation
# ---------------------------------------------------------------------------

def _build_token(
    subject: str,
    token_type: str,
    extra_claims: dict[str, Any],
    expires_delta: timedelta,
) -> str:
    now = datetime.now(tz=timezone.utc)
    payload = {
        "sub": subject,
        "type": token_type,
        "jti": str(uuid.uuid4()),   # unique ID — used for blacklisting
        "iat": now,
        "exp": now + expires_delta,
        **extra_claims,
    }
    logger.debug("Building %s token for subject=%s", token_type, subject)
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=ALGORITHM)


def create_access_token(user_id: int, role: str, email: str) -> str:
    """Issue a short-lived access token (8 h)."""
    token = _build_token(
        subject=str(user_id),
        token_type="access",
        extra_claims={"role": role, "email": email},
        expires_delta=timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES),
    )
    logger.info("Issued access token for user_id=%s role=%s", user_id, role)
    return token


def create_refresh_token(user_id: int) -> str:
    """Issue a long-lived refresh token (7 d)."""
    token = _build_token(
        subject=str(user_id),
        token_type="refresh",
        extra_claims={},
        expires_delta=timedelta(minutes=REFRESH_TOKEN_EXPIRE_MINUTES),
    )
    logger.info("Issued refresh token for user_id=%s", user_id)
    return token


# ---------------------------------------------------------------------------
# Token verification
# ---------------------------------------------------------------------------

class TokenError(Exception):
    """Raised when a token is invalid, expired, or blacklisted."""


def decode_token(token: str, expected_type: str = "access") -> dict[str, Any]:
    """
    Decode and validate *token*.

    Raises TokenError on any problem so callers get a single exception type.
    """
    try:
        payload: dict[str, Any] = jwt.decode(
            token, settings.SECRET_KEY, algorithms=[ALGORITHM]
        )
    except JWTError as exc:
        logger.warning("JWT decode failed: %s", exc)
        raise TokenError(f"JWT decode failed: {exc}") from exc

    if payload.get("type") != expected_type:
        logger.warning(
            "Wrong token type: expected '%s', got '%s'",
            expected_type,
            payload.get("type"),
        )
        raise TokenError(
            f"Wrong token type: expected '{expected_type}', got '{payload.get('type')}'"
        )

    jti: str | None = payload.get("jti")
    if jti and jti in _token_blacklist:
        logger.warning("Rejected blacklisted token jti=%s", jti)
        raise TokenError("Token has been revoked")

    return payload


# ---------------------------------------------------------------------------
# Blacklist (logout)
# ---------------------------------------------------------------------------

def blacklist_token(token: str) -> None:
    """
    Add a token's JTI to the blacklist so it can no longer be used.
    In production, persist this to Redis with TTL = token's remaining lifetime.
    """
    try:
        payload = jwt.decode(
            token,
            settings.SECRET_KEY,
            algorithms=[ALGORITHM],
            options={"verify_exp": False},  # still blacklist even if just expired
        )
        jti: str | None = payload.get("jti")
        if jti:
            _token_blacklist.add(jti)
            logger.info("Blacklisted token jti=%s", jti)
    except JWTError as exc:
        logger.debug("Malformed token received for blacklist: %s", exc)
        pass  # malformed token — nothing to blacklist


def is_blacklisted(jti: str) -> bool:
    return jti in _token_blacklist