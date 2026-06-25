import logging

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.core.logging import configure_logging
from app.routers import auth, inventory, notifications, orders, products, safe_stock, suppliers

configure_logging()
logger = logging.getLogger(__name__)
logger.info("Starting AIRA application")

app = FastAPI(
    title="AIRA — Autonomous Inventory Replenishment Agent",
    version="1.1.0",
)

app.include_router(auth.router)
app.include_router(suppliers.router)
app.include_router(products.router)
app.include_router(inventory.router)
app.include_router(notifications.router)
app.include_router(orders.router)
app.include_router(safe_stock.router)

# -----------------------------------------------------------------------
# Global exception handlers — enforce envelope format on ALL errors
# -----------------------------------------------------------------------

@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
    """Converts FastAPI HTTPException to {success, data, message} envelope."""
    return JSONResponse(
        status_code=exc.status_code,
        content={"success": False, "data": None, "message": exc.detail},
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    """
    Converts Pydantic validation errors (422) to {success, data, message} envelope.
    Extracts the first error message for a clean, readable message.
    """
    errors = exc.errors()
    first_error = errors[0] if errors else {}
    field = " -> ".join(str(loc) for loc in first_error.get("loc", []))
    msg = first_error.get("msg", "Invalid request.")
    message = f"{msg} (field: {field})" if field else msg

    return JSONResponse(
        status_code=422,
        content={"success": False, "data": None, "message": message},
    )


@app.get("/health")
def health_check():
    return {"success": True, "data": {"status": "ok"}, "message": None}
<<<<<<< HEAD
=======

from app.routers import products
from app.routers import inventory
from backend import app

app.include_router(products.router)
app.include_router(inventory.router)

#Member 3 - Safe Stock
from app.routers import safe_stock
app.include_router(safe_stock.router)
>>>>>>> origin/feature/member3-safe-stock
