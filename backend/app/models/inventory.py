from sqlalchemy import Column, Integer, Boolean, DateTime, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
import uuid

from app.models.base import Base


class Inventory(Base):
    __tablename__ = "inventory"

    inventory_id = Column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4
    )

    sku_id = Column(
        UUID(as_uuid=True),
        ForeignKey("sku_master.sku_id"),
        nullable=False
    )

    current_stock = Column(Integer, nullable=False)

    system_safe_stock = Column(Integer)

    company_override_safe_stock = Column(Integer)

    override_active = Column(
        Boolean,
        default=False
    )

    pending_order_qty = Column(Integer)

    last_replenishment_qty = Column(Integer)

    last_replenishment_date = Column(DateTime)