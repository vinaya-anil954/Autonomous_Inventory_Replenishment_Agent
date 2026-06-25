"""
tests/test_safe_stock.py

Member 3 Tests
"""

from uuid import uuid4

from app.core.logger import logger


def test_get_safe_stock(client):
    """
    Test GET /inventory/{sku_id}/safe-stock
    """

    sku_id = str(uuid4())

    logger.info(
        f"Starting test_get_safe_stock for SKU {sku_id}"
    )

    response = client.get(
        f"/inventory/{sku_id}/safe-stock"
    )

    logger.info(
        f"Response received with status code {response.status_code}"
    )

    assert response.status_code == 200

    logger.info(
        "test_get_safe_stock passed"
    )


def test_safe_stock_response_structure(client):
    """
    Verify response structure.
    """

    sku_id = str(uuid4())

    logger.info(
        f"Starting response structure test for SKU {sku_id}"
    )

    response = client.get(
        f"/inventory/{sku_id}/safe-stock"
    )

    body = response.json()

    logger.info(
        "Response JSON received successfully"
    )

    assert response.status_code == 200

    assert "data" in body

    logger.info(
        "Response contains data field"
    )

    logger.info(
        "test_safe_stock_response_structure passed"
    )