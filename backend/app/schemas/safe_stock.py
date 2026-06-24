from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel


class SafeStockResponse(BaseModel):
    """
    GET /inventory/{skuId}/safe-stock
    """

    sku_id: UUID

    avg_daily_demand: float
    demand_std_dev: float

    forecasted_qty_7d: float
    forecasted_qty_30d: float

    calculated_safe_stock: float

    override_safe_stock: Optional[float] = None

    effective_safe_stock: float

    calculated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class SafeStockOverrideRequest(BaseModel):
    """
    POST /inventory/{skuId}/safe-stock/override
    """

    override_safe_stock: float
    reason: Optional[str] = None


class SafeStockOverrideResponse(BaseModel):
    """
    Response for Override Safe Stock
    """

    sku_id: UUID

    previous_safe_stock: float
    new_safe_stock: float

    reason: Optional[str] = None

    updated_at: datetime

    class Config:
        from_attributes = True


class DeleteOverrideResponse(BaseModel):
    """
    DELETE /inventory/{skuId}/safe-stock/override
    """

    sku_id: UUID

    message: str

    restored_safe_stock: float

    class Config:
        from_attributes = True