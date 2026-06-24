import uuid
from datetime import datetime
from enum import Enum
from sqlalchemy import Enum as SQLEnum
from sqlalchemy import Uuid,Integer,Float,String,DateTime,ForeignKey
from sqlalchemy.sql import func
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.orm import relationship
from app.models.base import Base, TimestampMixin

class NotificationStatus(Enum):
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    CANCELLED = "CANCELLED"
    SENT = "SENT"
    ACKNOWLEDGED = "ACKNOWLEDGED"

class ReplenishmentNotification(Base,TimestampMixin):
    __tablename__="replenishment_notification"

    notification_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4

    )

    run_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("agent_run.run_id"),

    )

    sku_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("sku_master.sku_id"),

    )

    supplier_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("supplier.supplier_id"),

    )

    current_stock: Mapped[int] = mapped_column(
        Integer
    )

    effective_safe_stock: Mapped[int] = mapped_column(
        Integer
    )

    agent_recommended_qty: Mapped[int] = mapped_column(
        Integer
    )

    employee_adjusted_qty: Mapped[int | None] = mapped_column(
        Integer,
        default=None
    )

    agent_rationale: Mapped[str|None] = mapped_column(
        String(1000)
    )

    status: Mapped[NotificationStatus] = mapped_column(
        SQLEnum(NotificationStatus),
        default=NotificationStatus.PENDING,
        nullable=False
    )

    actioned_by: Mapped[uuid.UUID | None] = mapped_column(
        Uuid,
        ForeignKey("user.user_id"),
        nullable=True
    )

    action_note: Mapped[str| None] = mapped_column(
        String(500)
    )

    actioned_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )

    created_at : Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    # ORM relationships (convenience attributes used by services)
    sku = relationship("SKUMaster", foreign_keys=[sku_id])
    supplier = relationship("Supplier", foreign_keys=[supplier_id])
    agent_run = relationship("AgentRun", foreign_keys=[run_id])
    actioned_user = relationship("User", foreign_keys=[actioned_by])
    # one-to-one link to ReplenishmentOrder (order.notification_id is unique)
    order = relationship(
        "ReplenishmentOrder",
        uselist=False,
        back_populates="notification",
    )


