from sqlalchemy import Column, String, Boolean, DateTime, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.sql import func
import uuid

from app.models.base import Base


class Product(Base):
    __tablename__ = "product"

    product_id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)

    code = Column(String, nullable=False)

    category = Column(String, nullable=False)

    supplier_id = Column(
        UUID(as_uuid=True),
        ForeignKey("supplier.supplier_id"),
        nullable=False
    )

    is_active = Column(Boolean, default=True)
    
    created_at = Column(
        DateTime,
        server_default=func.now()
    )
    managed_by = Column(
        UUID(as_uuid=True),
        ForeignKey("user.user_id")
    )

    