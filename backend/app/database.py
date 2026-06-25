import logging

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

logger.info("Database engine initialized")

def get_db():
    """Dependency to get database session for FastAPI routes."""
    logger.debug("Opening database session")
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
        logger.debug("Closed database session")
