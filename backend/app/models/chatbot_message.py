from uuid import UUID, uuid4
from datetime import datetime, timezone

from sqlalchemy import JSON, String, DateTime, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin


class ChatbotMessage(Base, TimestampMixin):

    __tablename__ = "chatbot_message"

    conversation_id: Mapped[UUID] = mapped_column(
        primary_key=True,
        default=uuid4
    )

    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.user_id"),
        nullable=False
    )

    messages: Mapped[dict] = mapped_column(
        JSON,
        nullable=False
    )

    intent_resolved: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True
    )

    action_taken: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda:datetime.now(timezone.utc),
        nullable=False
    )