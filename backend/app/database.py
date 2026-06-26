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
# =============================================================================

import logging
from typing import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session

from app.config import settings

logger = logging.getLogger(__name__)

engine = create_engine(settings.DATABASE_URL)

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine
)


def get_db() -> Generator[Session, None, None]:
    """
    FastAPI dependency that provides a database session per request.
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
