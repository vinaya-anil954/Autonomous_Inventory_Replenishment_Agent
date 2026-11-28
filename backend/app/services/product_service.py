# =============================================================================
# services/product_service.py  —  Member 2
#
# Business logic for:
#   GET  /api/v1/products/          — get_all  (paginated + filtered list)
#   POST /api/v1/products/          — create   (product + sku_master + inventory)
#   PUT  /api/v1/products/{sku_id}  — update   (mutable fields only)
# =============================================================================

import logging
import math
from typing import Optional
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models.product import Product
from app.models.sku_master import SKUMaster
from app.models.inventory import Inventory
from app.models.supplier import Supplier
from app.schemas.product import ProductCreate, ProductUpdate

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Private helpers
# ---------------------------------------------------------------------------

def _get_effective_safe_stock(inventory: Inventory) -> Optional[int]:
    """Returns the currently active safe stock value."""
    if inventory.override_active and inventory.company_override_safe_stock is not None:
        return inventory.company_override_safe_stock
    return inventory.system_safe_stock


def _compute_stock_status(current_stock: int, effective_safe_stock: Optional[int]) -> str:
    if effective_safe_stock is None:
        return "HEALTHY"
    return "HEALTHY" if current_stock > effective_safe_stock else "AT_RISK"


def _build_product_dict(sku: SKUMaster, product: Product, inventory: Inventory, supplier: Optional[Supplier]) -> dict:
    """Assembles the response dict from joined ORM objects."""
    effective_ss = _get_effective_safe_stock(inventory)
    return {
        "sku_id": str(sku.sku_id),
        "name": product.code,           # product.code stores the display name
        "sku": sku.sku_code,
        "category": product.category,
        "supplier_id": str(product.supplier_id),
        "supplier_name": supplier.name if supplier else None,
        "unit_price": float(sku.unit_price),
        "unit_of_measure": sku.unit_of_measure,
        "current_stock": inventory.current_stock,
        "effective_safe_stock": effective_ss,
        "stock_status": _compute_stock_status(inventory.current_stock, effective_ss),
        "is_active": product.is_active,
        "created_at": product.created_at.isoformat() if product.created_at else None,
    }


# =============================================================================
# FUNCTION 1: get_all
# Handles: GET /api/v1/products/
# Returns paginated list with optional filters.
# =============================================================================
def get_all(
    db: Session,
    *,
    category: Optional[str] = None,
    supplier_id: Optional[UUID] = None,
    low_stock: Optional[bool] = None,
    search: Optional[str] = None,
    page: int = 0,
    size: int = 20,
    current_user_role: str = "EMPLOYEE",
):
    logger.info(
        "get_all products | category=%s supplier=%s low_stock=%s search=%s page=%d size=%d",
        category, supplier_id, low_stock, search, page, size,
    )

    # Build base join: sku_master → product → inventory
    query = (
        db.query(SKUMaster, Product, Inventory, Supplier)
        .join(Product, SKUMaster.product_id == Product.product_id)
        .join(Inventory, Inventory.sku_id == SKUMaster.sku_id)
        .outerjoin(Supplier, Supplier.supplier_id == Product.supplier_id)
        .filter(Product.is_active == True)
    )

    # ── Filters ──────────────────────────────────────────────────────────────
    if category:
        query = query.filter(Product.category == category.upper())

    if supplier_id:
        query = query.filter(Product.supplier_id == supplier_id)

    if search:
        pattern = f"%{search}%"
        query = query.filter(
            Product.code.ilike(pattern) | SKUMaster.sku_code.ilike(pattern)
        )

    # Apply low_stock filter after effective safe stock is known (post-fetch)
    # Get total count before pagination (without low_stock filter for accuracy)
    total = query.count()

    # Paginate
    rows = query.offset(page * size).limit(size).all()

    content = []
    for sku, product, inventory, supplier in rows:
        item = _build_product_dict(sku, product, inventory, supplier)

        # post-filter: low_stock means current_stock <= effective_safe_stock
        if low_stock is not None:
            eff_ss = item["effective_safe_stock"]
            is_low = (eff_ss is not None) and (item["current_stock"] <= eff_ss)
            if low_stock != is_low:
                continue

        content.append(item)

    total_pages = math.ceil(total / size) if size else 1
    logger.info("get_all products → %d / %d records", len(content), total)

    return {
        "total_elements": total,
        "total_pages": total_pages,
        "page": page,
        "size": size,
        "content": content,
    }


# =============================================================================
# FUNCTION 2: create
# Handles: POST /api/v1/products/
# Creates Product + SKUMaster + Inventory in one transaction.
# =============================================================================
def create(
    db: Session,
    *,
    data: ProductCreate,
    current_user_id: UUID,
):
    logger.info("create product | sku=%s category=%s", data.sku, data.category)

    # Guard: SKU code must be unique
    existing = db.query(SKUMaster).filter(SKUMaster.sku_code == data.sku).first()
    if existing:
        raise HTTPException(status_code=409, detail=f"SKU '{data.sku}' already exists.")

    # Guard: supplier must exist
    supplier = db.query(Supplier).filter(Supplier.supplier_id == data.supplier_id).first()
    if not supplier:
        raise HTTPException(status_code=404, detail="Supplier not found.")

    try:
        # 1. Create product row  (product.code stores the human-readable name)
        product = Product(
            code=data.name,
            category=data.category,
            supplier_id=data.supplier_id,
            managed_by=current_user_id,
        )
        db.add(product)
        db.flush()   # get product.product_id without committing

        # 2. Create sku_master row
        sku = SKUMaster(
            product_id=product.product_id,
            sku_code=data.sku,
            unit_price=data.unit_price,
            unit_of_measure=data.unit_of_measure,
        )
        db.add(sku)
        db.flush()   # get sku.sku_id

        # 3. Create inventory row with initial stock
        override_active = data.safe_stock_override is not None
        inventory = Inventory(
            sku_id=sku.sku_id,
            current_stock=data.initial_stock,
            system_safe_stock=None,
            company_override_safe_stock=data.safe_stock_override,
            override_active=override_active,
            pending_order_qty=0,
        )
        db.add(inventory)

        db.commit()
        db.refresh(product)
        db.refresh(sku)
        db.refresh(inventory)

        logger.info(
            "Product created | sku_id=%s sku_code=%s stock=%d",
            sku.sku_id, sku.sku_code, inventory.current_stock,
        )

        result = _build_product_dict(sku, product, inventory, supplier)
        result["initial_stock"] = data.initial_stock
        return result

    except HTTPException:
        db.rollback()
        raise
    except Exception as exc:
        db.rollback()
        logger.error("create product failed | sku=%s | error=%s", data.sku, exc)
        raise HTTPException(status_code=500, detail=f"Could not create product: {exc}") from exc


# =============================================================================
# FUNCTION 3: update
# Handles: PUT /api/v1/products/{sku_id}
# Updates mutable fields on the product and sku_master rows.
# sku_code is intentionally NOT updatable.
# =============================================================================
def update(
    db: Session,
    *,
    sku_id: UUID,
    data: ProductUpdate,
    current_user_id: UUID,
):
    logger.info("update product | sku_id=%s", sku_id)

    sku = db.query(SKUMaster).filter(SKUMaster.sku_id == sku_id).first()
    if not sku:
        raise HTTPException(status_code=404, detail="Product not found.")

    product = db.query(Product).filter(Product.product_id == sku.product_id).first()
    if not product:
        raise HTTPException(status_code=404, detail="Product record inconsistency.")

    inventory = db.query(Inventory).filter(Inventory.sku_id == sku_id).first()
    if not inventory:
        raise HTTPException(status_code=404, detail="Inventory record not found.")

    # Guard: supplier must exist if changing it
    supplier = db.query(Supplier).filter(Supplier.supplier_id == data.supplier_id).first()
    if not supplier:
        raise HTTPException(status_code=404, detail="Supplier not found.")

    try:
        # Update product fields
        product.code = data.name
        product.category = data.category
        product.supplier_id = data.supplier_id

        # Update sku_master fields
        sku.unit_price = data.unit_price
        sku.unit_of_measure = data.unit_of_measure

        # Update safe stock override
        if data.safe_stock_override is not None:
            inventory.company_override_safe_stock = data.safe_stock_override
            inventory.override_active = True
        else:
            inventory.company_override_safe_stock = None
            inventory.override_active = False

        db.commit()
        db.refresh(product)
        db.refresh(sku)
        db.refresh(inventory)

        logger.info("Product updated | sku_id=%s", sku_id)
        return _build_product_dict(sku, product, inventory, supplier)

    except HTTPException:
        db.rollback()
        raise
    except Exception as exc:
        db.rollback()
        logger.error("update product failed | sku_id=%s | error=%s", sku_id, exc)
        raise HTTPException(status_code=500, detail=f"Could not update product: {exc}") from exc