import enum
import uuid
from datetime import datetime

from sqlalchemy import DateTime, Enum, ForeignKey, Numeric
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin


class TrendDirection(str, enum.Enum):
    RISING = "RISING"
    STABLE = "STABLE"
    DECLINING = "DECLINING"


class DemandTrend(Base, TimestampMixin):
    __tablename__ = "demand_trends"

    trend_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4
    )

    sku_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("sku_master.sku_id"),
        nullable=False
    )

    avg_daily_demand: Mapped[float] = mapped_column(
        Numeric(10, 2)
    )

    demand_std_dev: Mapped[float] = mapped_column(
        Numeric(10, 2)
    )

    trend_direction: Mapped[TrendDirection] = mapped_column(
        Enum(TrendDirection, name="trend_direction_enum")
    )

    forecasted_qty_7d: Mapped[float] = mapped_column(
        Numeric(10, 2)
    )

    forecasted_qty_30d: Mapped[float] = mapped_column(
        Numeric(10, 2)
    )

    calculated_at: Mapped[datetime] = mapped_column(
        DateTime
    )