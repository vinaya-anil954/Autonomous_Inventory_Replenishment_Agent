# =============================================================================
# routers/inventory.py  —  Member 2
#
# Routes:
#   GET  /api/v1/inventory/{skuId}          — get stock level + demand details
#   PUT  /api/v1/inventory/{skuId}/adjust   — manual stock adjustment
#
# NOTE: The adjust endpoint is PUT (not POST) — per the API reference doc.
# =============================================================================

import logging
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.core.response import success_response
from app.schemas.inventory import StockAdjustRequest
from app.services import inventory_service

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/inventory",
    tags=["Inventory"]
)


# =============================================================================
# ENDPOINT 1: GET /api/v1/inventory/{skuId}
# Returns current stock, safe stock, and demand metrics for one product.
# Access: All roles. SUPPLIER restricted to their own products.
# =============================================================================
@router.get("/{sku_id}")
def get_inventory(
    sku_id: UUID,                         # taken from the URL path
    db: Session = Depends(get_db),
    # TODO: add current_user = Depends(require_roles("EMPLOYEE","ADMIN","SUPER_ADMIN","SUPPLIER"))
):
    logger.info("GET /inventory/%s", sku_id)

    result = inventory_service.get_by_sku_id(
        db=db,
        sku_id=sku_id,
        # TODO: pass current_user.role and current_user.supplier_id once auth is ready
        current_user_role="EMPLOYEE",
    )
    return success_response(data=result)


# =============================================================================
# ENDPOINT 2: PUT /api/v1/inventory/{skuId}/adjust
# Manually adjusts stock up or down.
# Writes to audit_log. Blocks if result would be negative.
# Access: ADMIN, SUPER_ADMIN only.
# =============================================================================
@router.put("/{sku_id}/adjust")
def adjust_stock(
    sku_id: UUID,
    body: StockAdjustRequest,             # validated by schema — qty cannot be 0
    db: Session = Depends(get_db),
    # TODO: add current_user = Depends(require_roles("ADMIN", "SUPER_ADMIN"))
):
    logger.info("PUT /inventory/%s/adjust | qty=%d | reason=%s", sku_id, body.adjustment_qty, body.reason)

    result = inventory_service.adjust_stock(
        db=db,
        sku_id=sku_id,
        data=body,
        current_user_id=UUID("00000000-0000-0000-0000-000000000001"),
        # TODO: replace with current_user.user_id
    )
    return success_response(data=result)