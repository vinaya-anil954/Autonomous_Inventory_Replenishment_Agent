from fastapi import FastAPI

from app.routers import auth
from app.routers import suppliers

app = FastAPI(
    title="AIRA - Autonomous Inventory Replenishment Agent",
    version="1.0.0",
)

app.include_router(auth.router)
app.include_router(suppliers.router)