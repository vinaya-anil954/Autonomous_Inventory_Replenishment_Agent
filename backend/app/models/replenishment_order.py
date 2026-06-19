import uuid
from decimal import Decimal
from enum import Enum
from datetime import datetime
from sqlalchemy import Uuid,Integer,Numeric, String, ForeignKey,DateTime
from sqlalchemy import Enum as SQLEnum
from sqlalchemy.orm import Mapped, mapped_column
from app.models.base import Base,TimestampMixin

class OrderStatus(Enum):
    ORDER_PLACED = "ORDER_PLACED"
    ACKNOWLEDGED = "ACKNOWLEDGED"
    IN_TRANSIT = "IN_TRANSIT"
    DELIVERED = "DELIVERED"
    CANCELLED = "CANCELLED"

class ReplenishmentOrder(Base,TimestampMixin):
    __tablename__="replenishment_order"

    order_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4
    )

    notification_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("replenishment_notification.notification_id"),
        unique=True
    )

    sku_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("sku_master.sku_id")
    )

    supplier_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("supplier.supplier_id"),
        nullable=False
    )

    ordered_qty: Mapped[int] = mapped_column(
        Integer,

    )

    status: Mapped[OrderStatus] = mapped_column(
        SQLEnum(OrderStatus),
        default=OrderStatus.ORDER_PLACED,
        nullable=False
    )

    requested_delivery_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False
    )

    expected_delivery_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False
    )

    cancelled_by : Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("user.user_id"),
        nullable=True
    )

    cancellation_reason: Mapped[str|None] = mapped_column(
        String(500),
        nullable=True
    )

    acknowledged_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )

    delivered_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )

    created_by: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("user.user_id")
    )





