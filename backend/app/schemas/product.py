# =============================================================================
# schemas/product.py  —  Member 2
#
# WHAT IS THIS FILE?
# A schema describes the SHAPE of data. It says:
#   - What fields must come IN when someone calls the API
#   - What fields go OUT in the response
# Pydantic validates all of this automatically. You write zero manual checks.
#
# KEY CONCEPTS:
#   BaseModel      → every schema inherits from this (it's the Pydantic parent class)
#   Optional[X]    → the field is not required; defaults to None if not sent
#   Field(ge=0)    → ge = "greater than or equal to". Pydantic rejects negative values.
#   Field(gt=0)    → gt = "greater than". Pydantic rejects zero or negative.
#   Literal[...]   → the field can ONLY be one of the listed strings
#   from_attributes = True  → lets Pydantic read from SQLAlchemy model objects (not just dicts)
# =============================================================================

import logging
from typing import List, Literal, Optional
from uuid import UUID
from datetime import datetime
from pydantic import BaseModel, Field

# Logger for this file — logs go to the same place as the rest of the app
logger = logging.getLogger(__name__)


# -----------------------------------------------------------------------------
# CATEGORY ENUM
# Only these values are accepted for the category field.
# If someone sends "FOOD" or "food", FastAPI auto-rejects with 422.
# -----------------------------------------------------------------------------
CategoryEnum = Literal[
    "GROCERY",
    "ELECTRONICS",
    "PERSONAL_CARE",
    "HOUSEHOLD",
    "STATIONERY",
    "APPAREL",
    "OTHER"
]


# -----------------------------------------------------------------------------
# 1. ProductCreate — REQUEST body for POST /api/v1/products
#
# This is what the caller sends when creating a new product.
# Every field here is REQUIRED unless marked Optional.
# FastAPI reads this and validates automatically before your code even runs.
# -----------------------------------------------------------------------------
class ProductCreate(BaseModel):
    name: str                                       # e.g. "Basmati Rice 5kg"
    sku: str                                        # e.g. "GRC-1001" — must be unique
    category: CategoryEnum                          # must match one of the 7 values above
    supplier_id: UUID                               # UUID of the linked supplier
    initial_stock: int = Field(..., ge=0)           # opening stock — cannot be negative
    unit_price: float = Field(..., gt=0)            # price per unit — must be > 0
    unit_of_measure: str                            # e.g. "KG", "UNIT", "LITRE"
    safe_stock_override: Optional[int] = Field(default=None, ge=0)
    # ↑ Optional: if NOT sent → system calculates safe stock automatically
    #             if sent     → this fixed number is used as safe stock


# -----------------------------------------------------------------------------
# 2. ProductUpdate — REQUEST body for PUT /api/v1/products/{skuId}
#
# For updates, all fields are REQUIRED (per API spec — this is a full replace).
# Note: sku is NOT included — SKU cannot be changed after creation.
# safe_stock_override is still Optional — send null to revert to system calculation.
# -----------------------------------------------------------------------------
class ProductUpdate(BaseModel):
    name: str
    category: CategoryEnum
    supplier_id: UUID
    unit_price: float = Field(..., gt=0)
    unit_of_measure: str
    safe_stock_override: Optional[int] = Field(default=None, ge=0)


# -----------------------------------------------------------------------------
# 3. ProductResponse — RESPONSE for POST (201) and single product GET
#
# This is what gets sent BACK to the caller.
# It does NOT inherit from ProductCreate — it has its own fields.
# Some fields come from different tables (supplier_name from supplier table,
# current_stock from inventory table) — the service joins these.
# -----------------------------------------------------------------------------
class ProductResponse(BaseModel):
    sku_id: UUID                                    # the auto-generated ID (maps to sku_id in DB)
    name: str
    sku: str
    category: str
    supplier_id: UUID
    supplier_name: Optional[str] = None            # joined from supplier table
    unit_price: float
    unit_of_measure: str
    initial_stock: Optional[int] = None            # shown on creation response
    effective_safe_stock: Optional[int] = None     # override if set, else system-calculated
    stock_status: Optional[str] = None             # "HEALTHY" or "AT_RISK"
    is_active: bool = True
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True   # read from SQLAlchemy model objects


# -----------------------------------------------------------------------------
# 4. ProductListItem — one item inside the paginated list response
#    Matches the "content" array in GET /products response from the API spec
# -----------------------------------------------------------------------------
class ProductListItem(BaseModel):
    sku_id: UUID
    name: str
    sku: str
    category: str
    supplier_id: UUID
    supplier_name: Optional[str] = None
    unit_price: float
    current_stock: Optional[int] = None
    effective_safe_stock: Optional[int] = None
    stock_status: Optional[str] = None             # "HEALTHY" or "AT_RISK"

    class Config:
        from_attributes = True


# -----------------------------------------------------------------------------
# 5. ProductListResponse — RESPONSE for GET /api/v1/products (paginated list)
#    Wraps the list of products with pagination metadata
# -----------------------------------------------------------------------------
class ProductListResponse(BaseModel):
    total_elements: int     # total matching products in the DB
    total_pages: int        # how many pages at this page size
    page: int               # current page (0-indexed)
    size: int               # items per page
    content: List[ProductListItem]   # the actual product list


    