# =============================================================================
# database.py  —  shared
#
# WHAT IS THIS FILE?
# Sets up the connection to PostgreSQL.
#
# get_db() is a FastAPI "dependency" — every router function that needs the
# database adds `db: Session = Depends(get_db)` to its parameters.
# FastAPI automatically calls get_db(), opens a session, passes it in,
# and closes it when the request is done.
#
# get_async_db() is the async equivalent used by routers/services that
# rely on SQLAlchemy's async interface (orders, notifications).
# =============================================================================

import logging
from typing import AsyncGenerator, Generator

from sqlalchemy import create_engine
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker, Session

from app.config import settings

logger = logging.getLogger(__name__)

# ── Synchronous engine (used by most services) ────────────────────────────────
# pool_size=2 keeps only 2 persistent connections open.
# This leaves room in Supabase's free-tier pool for alembic/scripts.
engine = create_engine(
    settings.DATABASE_URL,
    pool_size=2,
    max_overflow=1,
    pool_pre_ping=True,
)

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine
)

# ── Asynchronous engine (used by orders & notifications services) ─────────────
# Uses ASYNC_DATABASE_URL from .env (direct Supabase connection, port 5432).
# Falls back to deriving from DATABASE_URL if not set.
_async_url = settings.ASYNC_DATABASE_URL or settings.DATABASE_URL.replace(
    "postgresql://", "postgresql+asyncpg://", 1
).replace(
    "postgres://", "postgresql+asyncpg://", 1
)

async_engine = create_async_engine(_async_url, echo=False)

AsyncSessionLocal = sessionmaker(
    bind=async_engine,
    class_=AsyncSession,
    autocommit=False,
    autoflush=False,
    expire_on_commit=False,
)


def get_db() -> Generator[Session, None, None]:
    """
    FastAPI dependency that provides a synchronous database session per request.
    Yields the session, then closes it automatically after the request.
    """
    db = SessionLocal()
    try:
        yield db
    except Exception as e:
        logger.error("DB session error: %s", str(e))
        db.rollback()
        raise
    finally:
        db.close()


async def get_async_db() -> AsyncGenerator[AsyncSession, None]:
    """
    FastAPI dependency that provides an async database session per request.
    Used by routers/services that rely on SQLAlchemy's async interface.
    """
    async with AsyncSessionLocal() as db:
        try:
            yield db
        except Exception as e:
            logger.error("Async DB session error: %s", str(e))
            await db.rollback()
            raise

