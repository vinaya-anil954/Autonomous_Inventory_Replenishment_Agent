"""
app/integrations/safe_stock_client.py
Member 6 owns this file.

This module is the single call-site through which Member 6's order service
triggers Member 3's safe stock recalculation after a DELIVERED status transition.

Interface contract (agree with Member 3 before building):
  - Function:  trigger_safe_stock_recalc(sku_id, db)
  - Input:     sku_id (UUID), async SQLAlchemy session
  - Returns:   None (fire-and-forget; errors are caught and logged by caller)

Member 3 should expose either:
  A) A callable in app/services/safe_stock_service.py — preferred for same-process call
  B) An internal HTTP endpoint if they isolate the scheduler — use httpx then

Current implementation assumes (A): direct function call.
Swap the import + call if Member 3 goes with (B).
"""

from __future__ import annotations

import logging
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)


async def trigger_safe_stock_recalc(
    sku_id: uuid.UUID,
    db: AsyncSession,
) -> None:
    """
    Calls Member 3's safe stock recalculation for the given SKU.

    This is intentionally a thin wrapper so the call site in order_service.py
    never needs to know whether Member 3 implemented a function or an API.
    """
    logger.info("safe_stock_client: triggering recalc for sku_id=%s", sku_id)

    try:
        # --- Option A: direct function import (same process) ---
        # Uncomment once Member 3's service is ready.
        # from app.services.safe_stock_service import recalculate_safe_stock_for_sku
        # await recalculate_safe_stock_for_sku(sku_id=sku_id, db=db)

        # --- Placeholder until Member 3 delivers their interface ---
        logger.warning(
            "safe_stock_client: recalculation interface not yet available "
            "for sku_id=%s — skipping. Wire up once Member 3 delivers.",
            sku_id,
        )

    except Exception as exc:  # noqa: BLE001
        # Re-raise so the caller (order_service._handle_delivery) can decide
        # whether to fail the request or swallow.
        logger.error(
            "safe_stock_client: recalculation failed for sku_id=%s: %s", sku_id, exc
        )
        raise