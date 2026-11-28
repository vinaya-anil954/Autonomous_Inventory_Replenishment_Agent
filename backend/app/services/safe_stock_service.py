"""
app/services/safe_stock_service.py

Member 3
Safe Stock Calculation Logic
"""

import math
from sqlalchemy.orm import Session

from app.models.demand_trend import DemandTrend
from app.core.logger import logger


SERVICE_LEVEL_Z = 1.65


def calculate_average_demand(sales):
    """
    Calculate average daily demand.
    """

    logger.info("Calculating average demand")

    if not sales:
        logger.warning("No sales data found")
        return 0

    total_qty = sum(s.qty_sold for s in sales)

    average = total_qty / len(sales)

    logger.info(f"Average demand: {average}")

    return average


def calculate_std_deviation(sales):
    """
    Calculate demand variation.
    """

    logger.info("Calculating standard deviation")

    if not sales:
        logger.warning("No sales data found")
        return 0

    quantities = [s.qty_sold for s in sales]

    mean = sum(quantities) / len(quantities)

    variance = sum(
        (x - mean) ** 2 for x in quantities
    ) / len(quantities)

    std_dev = math.sqrt(variance)

    logger.info(f"Standard deviation: {std_dev}")

    return std_dev


def calculate_safe_stock(std_dev, lead_time_days):
    """
    Calculate safe stock.
    """

    logger.info(
        f"Calculating safe stock for lead time {lead_time_days}"
    )

    safe_stock = round(
        SERVICE_LEVEL_Z *
        std_dev *
        math.sqrt(lead_time_days),
        2
    )

    logger.info(f"Safe stock: {safe_stock}")

    return safe_stock


def get_safe_stock(db: Session, sku_id):
    """
    Used by:
    GET /inventory/{skuId}/safe-stock
    """

    logger.info(
        f"Fetching safe stock for SKU {sku_id}"
    )

    trend = (
        db.query(DemandTrend)
        .filter(DemandTrend.sku_id == sku_id)
        .first()
    )

    if not trend:
        logger.warning(
            f"No demand trend found for SKU {sku_id}"
        )

    return trend