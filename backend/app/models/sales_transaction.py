import uuid

from sqlalchemy import Date, ForeignKey, Integer, Numeric
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin


class SalesTransaction(Base, TimestampMixin):
    __tablename__ = "sales_transactions"

    sale_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4
    )

    sku_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("sku_master.sku_id"),
        nullable=False
    )

    qty_sold: Mapped[int] = mapped_column(
        Integer,
        nullable=False
    )

    sale_date: Mapped[Date] = mapped_column(
        Date,
        nullable=False
    )

    unit_price: Mapped[float] = mapped_column(
        Numeric(10, 2),
        nullable=False
    )