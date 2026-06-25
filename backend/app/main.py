# =============================================================================
# main.py  —  shared
#
# This is the entry point of the FastAPI app.
# Each member registers their own routers here.
# The exception handlers ensure ALL errors return the standard envelope format.
# =============================================================================

import logging
import logging.config

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

# ── Logging setup ────────────────────────────────────────────────────────────
# Sets up logging for the whole app. Every file uses logging.getLogger(__name__)
# and those logs flow through this config.
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    datefmt="%Y-%m-%dT%H:%M:%S",
)
logger = logging.getLogger(__name__)

# ── App ───────────────────────────────────────────────────────────────────────
app = FastAPI(
    title="AIRA — Autonomous Inventory Replenishment Agent",
    version="1.1.0",
)

<<<<<<< Updated upstream

# ── Global exception handlers ─────────────────────────────────────────────────
# These make sure every error (not just your own raises) also returns
# { flag/success, data, message } format instead of FastAPI's default shape.

@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
    logger.warning("HTTPException | %s %s | %d | %s", request.method, request.url.path, exc.status_code, exc.detail)
=======
@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
>>>>>>> Stashed changes
    return JSONResponse(
        status_code=exc.status_code,
        content={"success": False, "data": None, "message": exc.detail},
    )

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    errors = exc.errors()
    first = errors[0] if errors else {}
    field = " -> ".join(str(loc) for loc in first.get("loc", []))
    msg = first.get("msg", "Invalid request.")
    message = f"{msg} (field: {field})" if field else msg
<<<<<<< Updated upstream
    logger.warning("Validation error | %s %s | %s", request.method, request.url.path, message)
=======
>>>>>>> Stashed changes
    return JSONResponse(
        status_code=422,
        content={"success": False, "data": None, "message": message},
    )

<<<<<<< Updated upstream

# ── Routers ───────────────────────────────────────────────────────────────────

# Member 1 — Auth + Suppliers
# from app.routers import auth, suppliers
# app.include_router(auth.router)
# app.include_router(suppliers.router)

=======
>>>>>>> Stashed changes
# Member 2 — Products + Inventory
from app.routers import products, inventory
app.include_router(products.router, prefix="/api/v1")
app.include_router(inventory.router, prefix="/api/v1")
<<<<<<< Updated upstream

# Member 3 — Safe Stock
# from app.routers import safe_stock
# app.include_router(safe_stock.router, prefix="/api/v1")

# Member 4 — Agent
# from app.routers import agent
# app.include_router(agent.router, prefix="/api/v1")

# Member 5 — Policies + Chatbot
# from app.routers import policies, chatbot
# app.include_router(policies.router, prefix="/api/v1")
# app.include_router(chatbot.router, prefix="/api/v1")

# Member 6 — Notifications + Orders
from app.routers import notifications, orders
app.include_router(notifications.router, prefix="/api/v1")
app.include_router(orders.router, prefix="/api/v1")


@app.get("/health")
def health_check():
    logger.info("Health check called")
=======

@app.get("/health")
def health_check():
>>>>>>> Stashed changes
    return {"success": True, "data": {"status": "ok"}, "message": None}