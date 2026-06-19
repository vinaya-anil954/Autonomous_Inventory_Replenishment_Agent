from uuid import UUID, uuid4
from datetime import datetime,timezone

from sqlalchemy import String, Boolean, DateTime, Enum, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin


class PolicyDocument(Base, TimestampMixin):

    __tablename__ = "policy_document"

    policy_id: Mapped[UUID] = mapped_column(
        primary_key=True,
        default=uuid4
    )

    title: Mapped[str] = mapped_column(
        String(255),
        nullable=False
    )

    file_type: Mapped[str] = mapped_column(
        Enum("PDF", "DOCX", "TXT", name="file_type_enum"),
        nullable=False
    )

    scope: Mapped[str] = mapped_column(
        Enum(
            "GLOBAL",
            "CATEGORY",
            "SUPPLIER",
            name="policy_scope_enum"
        ),
        nullable=False
    )

    scope_ref_id: Mapped[UUID | None] = mapped_column(
        nullable=True
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False
    )

    uploaded_by: Mapped[UUID] = mapped_column(
        ForeignKey("users.user_id"),
        nullable=False
    )

    uploaded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )