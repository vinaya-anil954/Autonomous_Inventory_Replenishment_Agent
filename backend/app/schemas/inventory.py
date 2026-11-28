# =============================================================================
# schemas/inventory.py  —  Member 2
#
# WHAT IS THIS FILE?
# Schemas for two endpoints:
#   GET  /api/v1/inventory/{skuId}          — returns full stock details
#   PUT  /api/v1/inventory/{skuId}/adjust   — manual stock adjustment
#
# NOTE: There is NO InventoryCreate schema here.
# The inventory row is created AUTOMATICALLY inside product_service when a
# product is created. Nobody calls POST /inventory directly.
# =============================================================================

import logging
from typing import Optional
from uuid import UUID
from datetime import datetime
from pydantic import BaseModel, Field, field_validator

logger = logging.getLogger(__name__)


# -----------------------------------------------------------------------------
# 1. StockAdjustRequest — REQUEST body for PUT /api/v1/inventory/{skuId}/adjust
#
# adjustment_qty is SIGNED:
#   +50  → add 50 units to stock  (e.g. received new stock)
#   -20  → remove 20 units         (e.g. damage write-off)
#
# The service will reject if the result would go below zero.
# adjustment_qty cannot be zero (per API spec).
# -----------------------------------------------------------------------------
class StockAdjustRequest(BaseModel):
    adjustment_qty: int
    # Zero adjustments are rejected by the validator below.
    reason: str = Field(..., min_length=1)          # why the adjustment is happening
    adjusted_by: str = Field(..., min_length=1)     # userId of who is doing this (string per API spec)

    @field_validator("adjustment_qty")
    @classmethod
    def reject_zero_adjustment(cls, value: int) -> int:
        if value == 0:
            raise ValueError("adjustment_qty cannot be zero")
        return value


# -----------------------------------------------------------------------------
# 2. StockAdjustResponse — RESPONSE for PUT /api/v1/inventory/{skuId}/adjust
#
# Confirms exactly what changed.
# Matches the API spec response:
#   { skuId, previousStock, adjustment, newStock, reason, adjustedAt }
# -----------------------------------------------------------------------------
class StockAdjustResponse(BaseModel):
    sku_id: UUID
    previous_stock: int       # stock BEFORE the adjustment
    adjustment: int           # the signed amount applied
    new_stock: int            # stock AFTER the adjustment
    reason: str
    adjusted_at: datetime     # timestamp of when it happened

    class Config:
        from_attributes = True


# -----------------------------------------------------------------------------
# 3. InventoryResponse — RESPONSE for GET /api/v1/inventory/{skuId}
#
# This is the full picture of a product's stock health.
# Data comes from MULTIPLE tables joined in the service:
#   inventory table     → stock counts, safe stock values
#   sku_master table    → sku_code
#   demand_trend table  → avg_daily_demand, forecasted_qty_7d
#
# effective_safe_stock:
#   → if override_active is True  → use company_override_safe_stock
#   → if override_active is False → use system_safe_stock
#
# stock_status (calculated in service, not stored in DB):
#   → "HEALTHY"  : current_stock > effective_safe_stock
#   → "AT_RISK"  : projected stock will fall below safe stock before replenishment
#
# Matches the API spec response:
#   { skuId, currentStock, effectiveSafeStock, systemCalculatedSafeStock,
#     companyOverrideSafeStock, averageDailyDemand, forecastedDemandNextWeek,
#     stockStatus, lastUpdatedAt }
# -----------------------------------------------------------------------------
class InventoryResponse(BaseModel):
    sku_id: UUID
    current_stock: int
    effective_safe_stock: Optional[int] = None          # the one actually in use
    system_calculated_safe_stock: Optional[int] = None  # what the formula gave
    company_override_safe_stock: Optional[int] = None   # manual company value (null if not set)
    override_active: bool = False
    average_daily_demand: Optional[float] = None        # from demand_trend table
    forecasted_demand_next_week: Optional[float] = None # forecasted_qty_7d from demand_trend
    stock_status: str = "HEALTHY"                       # "HEALTHY" or "AT_RISK"
    last_updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True