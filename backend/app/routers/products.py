# =============================================================================
# routers/products.py  —  Member 2
#
# WHAT IS THIS FILE?
# The router is the "front door" — it defines the URL paths and HTTP methods.
# It does NOT contain any logic. It:
#   1. Receives the incoming request
#   2. Validates the request body/params (via schemas, automatically)
#   3. Calls the service function
#   4. Wraps the result in success_response() and returns it
#
# HOW FASTAPI WORKS HERE:
#   @router.get("/")        → responds to GET /api/v1/products
#   @router.post("/")       → responds to POST /api/v1/products
#   @router.put("/{sku_id}") → responds to PUT /api/v1/products/{skuId}
#
#   Depends(get_db)         → FastAPI automatically opens a DB session and passes it in
#   Depends(require_roles)  → Member 1's RBAC check — blocks wrong roles automatically
# =============================================================================

import logging
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db                        # DB session dependency
from app.core.response import success_response         # standard envelope wrapper
from app.schemas.product import ProductCreate, ProductUpdate
from app.services import product_service

logger = logging.getLogger(__name__)

# All routes in this file will be prefixed with /products
# and grouped under "Products" in the Swagger docs
router = APIRouter(
    prefix="/products",
    tags=["Products"]
)


# =============================================================================
# ENDPOINT 1: GET /api/v1/products
# Returns paginated, filtered product list.
# Access: EMPLOYEE, ADMIN, SUPER_ADMIN (all). SUPPLIER (own only).
# =============================================================================
@router.get("/")
def get_products(
    category: Optional[str] = Query(default=None),          # ?category=GROCERY
    supplier_id: Optional[UUID] = Query(default=None),      # ?supplierId=abc-123
    low_stock: Optional[bool] = Query(default=None),        # ?lowStock=true
    search: Optional[str] = Query(default=None),            # ?search=rice
    page: int = Query(default=0, ge=0),                     # ?page=0
    size: int = Query(default=20, ge=1, le=100),            # ?size=20
    db: Session = Depends(get_db),
    # TODO: add current_user = Depends(require_roles("EMPLOYEE","ADMIN","SUPER_ADMIN","SUPPLIER"))
    # once Member 1 finishes the RBAC dependency
):
    logger.info("GET /products | category=%s | low_stock=%s | page=%d | size=%d", category, low_stock, page, size)

    result = product_service.get_all(
        db=db,
        category=category,
        supplier_id=supplier_id,
        low_stock=low_stock,
        search=search,
        page=page,
        size=size,
        # TODO: pass current_user.role and current_user.supplier_id once auth is ready
        current_user_role="EMPLOYEE",
    )
    return success_response(data=result)


# =============================================================================
# ENDPOINT 2: POST /api/v1/products
# Creates a new product + sku_master + inventory.
# Access: ADMIN, SUPER_ADMIN only.
# =============================================================================
@router.post("/", status_code=201)
def create_product(
    body: ProductCreate,                # FastAPI validates this automatically against the schema
    db: Session = Depends(get_db),
    # TODO: add current_user = Depends(require_roles("ADMIN", "SUPER_ADMIN"))
):
    logger.info("POST /products | sku=%s | category=%s", body.sku, body.category)

    result = product_service.create(
        db=db,
        data=body,
        # TODO: replace with current_user.user_id once auth is ready
        current_user_id=UUID("00000000-0000-0000-0000-000000000001"),
    )
    return success_response(data=result, status_code=201)


# =============================================================================
# ENDPOINT 3: PUT /api/v1/products/{skuId}
# Updates mutable fields of an existing product.
# Access: ADMIN, SUPER_ADMIN only.
# =============================================================================
@router.put("/{sku_id}")
def update_product(
    sku_id: UUID,                        # taken from the URL path automatically
    body: ProductUpdate,                 # request body — validated by schema
    db: Session = Depends(get_db),
    # TODO: add current_user = Depends(require_roles("ADMIN", "SUPER_ADMIN"))
):
    logger.info("PUT /products/%s", sku_id)

    result = product_service.update(
        db=db,
        sku_id=sku_id,
        data=body,
        current_user_id=UUID("00000000-0000-0000-0000-000000000001"),
    )
    return success_response(data=result)