# =============================================================================
# services/inventory_service.py  —  Member 2
#
# WHAT IS THIS FILE?
# Logic for two endpoints:
#   GET /api/v1/inventory/{skuId}         — fetch stock details for a product
#   PUT /api/v1/inventory/{skuId}/adjust  — manually adjust stock level
#
# The skuId in the URL is the sku_master.sku_id (UUID).
# =============================================================================

import logging
from datetime import datetime
from uuid import UUID
from typing import Optional

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models.inventory import Inventory
from app.models.sku_master import SKUMaster
from app.models.product import Product
from app.models.demand_trend import DemandTrend
from app.models.audit_log import AuditLog
from app.models.supplier import Supplier
from app.schemas.inventory import StockAdjustRequest

logger = logging.getLogger(__name__)


def _get_effective_safe_stock(inventory: Inventory) -> Optional[int]:
    """Returns whichever safe stock value is currently active."""
    if inventory.override_active and inventory.company_override_safe_stock is not None:
        return inventory.company_override_safe_stock
    return inventory.system_safe_stock


def _compute_stock_status(current_stock: int, effective_safe_stock: Optional[int]) -> str:
    """Returns HEALTHY or AT_RISK based on current vs safe stock."""
    if effective_safe_stock is None:
        return "HEALTHY"
    return "HEALTHY" if current_stock > effective_safe_stock else "AT_RISK"


# =============================================================================
# FUNCTION 1: get_by_sku_id
# Handles: GET /api/v1/inventory/{skuId}
# Returns full stock details for one product.
# =============================================================================
def get_by_sku_id(
    db: Session,
    sku_id: UUID,
    current_user_role: str = "EMPLOYEE",
    current_user_supplier_id: Optional[UUID] = None,
):
    logger.info("get_inventory called | sku_id=%s | role=%s", sku_id, current_user_role)

    # Find the SKU
    sku = db.query(SKUMaster).filter(SKUMaster.sku_id == sku_id).first()
    if not sku:
        logger.warning("SKU not found: %s", sku_id)
        raise HTTPException(status_code=404, detail="Product not found. The provided productId does not exist.")

    # Find the linked product
    product = db.query(Product).filter(Product.product_id == sku.product_id).first()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found.")

    # SUPPLIER role: can only see their own products
    if current_user_role == "SUPPLIER":
        if current_user_supplier_id is None or product.supplier_id != current_user_supplier_id:
            logger.warning("Supplier %s tried to access sku %s not belonging to them", current_user_supplier_id, sku_id)
            raise HTTPException(status_code=403, detail="SUPPLIER accounts may only access products linked to their own account.")

    # Find the inventory row (linked via sku_id)
    inventory = db.query(Inventory).filter(Inventory.sku_id == sku_id).first()
    if not inventory:
        raise HTTPException(status_code=404, detail="Inventory record not found for this product.")

    # Try to get demand trend data (may not exist yet if agent hasn't run)
    demand = db.query(DemandTrend).filter(DemandTrend.sku_id == sku_id).first()

    # Calculate effective safe stock and status
    effective_ss = _get_effective_safe_stock(inventory)
    status = _compute_stock_status(inventory.current_stock, effective_ss)

    logger.info(
        "get_inventory success | sku_id=%s | current_stock=%d | status=%s",
        sku_id, inventory.current_stock, status
    )

    return {
        "sku_id": str(sku.sku_id),
        "current_stock": inventory.current_stock,
        "effective_safe_stock": effective_ss,
        "system_calculated_safe_stock": inventory.system_safe_stock,
        "company_override_safe_stock": inventory.company_override_safe_stock,
        "override_active": inventory.override_active,
        "average_daily_demand": float(demand.avg_daily_demand) if demand and demand.avg_daily_demand else None,
        "forecasted_demand_next_week": float(demand.forecasted_qty_7d) if demand and demand.forecasted_qty_7d else None,
        "stock_status": status,
        "last_updated_at": inventory.last_replenishment_date.isoformat() if inventory.last_replenishment_date else None,
    }


# =============================================================================
# FUNCTION 2: adjust_stock
# Handles: PUT /api/v1/inventory/{skuId}/adjust
#
# KEY RULES:
#   - adjustment_qty cannot be zero (caught by schema)
#   - resulting stock cannot go below zero
#   - every adjustment must be written to the audit_log table
# =============================================================================
def adjust_stock(
    db: Session,
    sku_id: UUID,
    data: StockAdjustRequest,
    current_user_id: UUID,
):
    logger.info(
        "adjust_stock called | sku_id=%s | qty=%d | reason=%s | by=%s",
        sku_id, data.adjustment_qty, data.reason, data.adjusted_by
    )

    # Find the inventory row
    inventory = db.query(Inventory).filter(Inventory.sku_id == sku_id).first()
    if not inventory:
        logger.warning("Inventory not found for sku_id=%s", sku_id)
        raise HTTPException(status_code=404, detail="Product not found. The provided productId does not exist.")

    # Check: would this adjustment make stock go negative?
    new_stock = inventory.current_stock + data.adjustment_qty
    if new_stock < 0:
        logger.warning(
            "Adjustment rejected — would result in negative stock | sku_id=%s | current=%d | adj=%d",
            sku_id, inventory.current_stock, data.adjustment_qty
        )
        raise HTTPException(
            status_code=400,
            detail="Stock cannot go below zero — this adjustment would result in negative stock."
        )

    previous_stock = inventory.current_stock

    try:
        # Apply the adjustment
        inventory.current_stock = new_stock

        # Write to audit_log — every stock change must be recorded
        # This is the immutable record of what changed, when, and why
        audit_entry = AuditLog(
            entity_type="INVENTORY",               # what type of record changed
            entity_id=inventory.inventory_id,      # which inventory row
            sku_id=sku_id,                          # which SKU
            field_changed="current_stock",          # which field changed
            old_value=str(previous_stock),          # value before
            new_value=str(new_stock),               # value after
            changed_by=current_user_id,             # who made this change
            changed_at=datetime.utcnow(),
        )
        db.add(audit_entry)

        db.commit()
        db.refresh(inventory)

        logger.info(
            "Stock adjusted successfully | sku_id=%s | %d → %d | by=%s",
            sku_id, previous_stock, new_stock, data.adjusted_by
        )

        return {
            "sku_id": str(sku_id),
            "previous_stock": previous_stock,
            "adjustment": data.adjustment_qty,
            "new_stock": new_stock,
            "reason": data.reason,
            "adjusted_at": datetime.utcnow().isoformat(),
        }

    except Exception as e:
        db.rollback()
        logger.error("Failed to adjust stock | sku_id=%s | error=%s", sku_id, str(e))
        raise HTTPException(status_code=500, detail="An error occurred while adjusting stock.")