"""
app/main.py

IMPORTANT — exception handlers at the bottom ensure that HTTPException
and Pydantic validation errors also return the {success, data, message}
envelope format, not FastAPI's default JSON error shape.
Every member should include these handlers in main.py.
"""

from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
"""
app/main.py

IMPORTANT — exception handlers at the bottom ensure that HTTPException
and Pydantic validation errors also return the {success, data, message}
envelope format, not FastAPI's default JSON error shape.
Every member should include these handlers in main.py.
"""

from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError

app = FastAPI(
    title="AIRA — Autonomous Inventory Replenishment Agent",
    version="1.1.0",
)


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


# -----------------------------------------------------------------------
# Routers — each member uncomments their own when ready
# -----------------------------------------------------------------------

# Member 1 — Auth + Suppliers
# from app.routers import auth, suppliers
# app.include_router(auth.router)
# app.include_router(suppliers.router)

# Member 2 — Products + Inventory
# from app.routers import products, inventory
# app.include_router(products.router)
# app.include_router(inventory.router)

# Member 3 — Safe Stock
# from app.routers import safe_stock
# app.include_router(safe_stock.router)

# Member 4 — Agent
# from app.routers import agent
# app.include_router(agent.router)

# Member 5 — Policies + Chatbot
# from app.routers import policies, chatbot
# app.include_router(policies.router)
# app.include_router(chatbot.router)

# Member 6 — Notifications + Orders
from app.routers import notifications, orders
app.include_router(notifications.router)
app.include_router(orders.router)


@app.get("/health")
def health_check():
    return {"success": True, "data": {"status": "ok"}, "message": None}
app = FastAPI(
    title="AIRA — Autonomous Inventory Replenishment Agent",
    version="1.1.0",
)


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


# -----------------------------------------------------------------------
# Routers — each member uncomments their own when ready
# -----------------------------------------------------------------------

# Member 1 — Auth + Suppliers
# from app.routers import auth, suppliers
# app.include_router(auth.router)
# app.include_router(suppliers.router)

# Member 2 — Products + Inventory
# from app.routers import products, inventory
# app.include_router(products.router)
# app.include_router(inventory.router)
from app.routers import products
from app.routers import inventory
from backend import app

app.include_router(products.router)
app.include_router(inventory.router)

# Member 3 — Safe Stock
# from app.routers import safe_stock
# app.include_router(safe_stock.router)

# Member 4 — Agent
# from app.routers import agent
# app.include_router(agent.router)

# Member 5 — Policies + Chatbot
# from app.routers import policies, chatbot
# app.include_router(policies.router)
# app.include_router(chatbot.router)

# Member 6 — Notifications + Orders
from app.routers import notifications, orders
app.include_router(notifications.router)
app.include_router(orders.router)


@app.get("/health")
def health_check():
    return {"success": True, "data": {"status": "ok"}, "message": None}

'''
from app.routers import products
from app.routers import inventory
from backend import app

app.include_router(products.router)
app.include_router(inventory.router)
'''