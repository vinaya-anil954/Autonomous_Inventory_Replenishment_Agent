import logging

from fastapi import FastAPI

from app.core.logging import configure_logging
from app.routers import auth
from app.routers import suppliers

configure_logging()
logger = logging.getLogger(__name__)
logger.info("Starting AIRA application")

app = FastAPI(
    title="AIRA - Autonomous Inventory Replenishment Agent",
    version="1.0.0",
)

app.include_router(auth.router)
app.include_router(suppliers.router)