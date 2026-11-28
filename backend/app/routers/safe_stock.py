"""
app/routers/safe_stock.py

Member 3 APIs
"""

from fastapi import APIRouter, Depends

from app.core.response import success_response
from app.schemas.safe_stock import SafeStockResponse
from app.core.logger import logger
from app.core.rbac import get_current_user, CurrentUser
from uuid import UUID

router = APIRouter(
    prefix="/inventory",
    tags=["Safe Stock"]
)


@router.get("/{sku_id}/safe-stock")
def get_safe_stock(
    sku_id: UUID,
    _: CurrentUser = Depends(get_current_user),
):
    """
    GET /inventory/{skuId}/safe-stock
    """

    logger.info(
        f"Safe stock request received for SKU {sku_id}"
    )

    data = {
        "sku_id": str(sku_id),          # must be str — JSONResponse can't serialize UUID
        "avg_daily_demand": 15,
        "demand_std_dev": 2.5,
        "forecasted_qty_7d": 105,
        "forecasted_qty_30d": 450,
        "calculated_safe_stock": 20,
        "override_safe_stock": None,
        "effective_safe_stock": 20,
        "calculated_at": None,
    }

    logger.info(
        f"Safe stock response returned for SKU {sku_id}"
    )

    return success_response(data)