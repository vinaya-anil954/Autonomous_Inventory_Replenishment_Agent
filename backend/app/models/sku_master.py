from sqlalchemy import Column, String, Numeric, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
import uuid

from app.models.base import Base


class SKUMaster(Base):
    __tablename__ = "sku_master"

    sku_id = Column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4
    )

    product_id = Column(
        UUID(as_uuid=True),
        ForeignKey("product.product_id"),
        nullable=False
    )

    sku_code = Column(
        String,
        unique=True,
        nullable=False
    )

    unit_price = Column(
        Numeric(10, 2),
        nullable=False
    )

    unit_of_measure = Column(
        String,
        nullable=False
    )