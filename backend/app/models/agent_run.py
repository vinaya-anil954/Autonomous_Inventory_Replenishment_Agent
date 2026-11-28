"""
app/models/agent_run.py

SQLAlchemy model for the agent_run table.
Owner: Member 4 (AI Agent Core)

One row per agent run (manual, scheduled, or chatbot-triggered).
Summary/lifecycle record only — per-product detail lives in
replenishment_notifications (Member 6's table).
"""

import uuid
import enum
from datetime import datetime

from sqlalchemy import ForeignKey, Integer, DateTime, JSON
from sqlalchemy import Enum as SAEnum
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin


class RunScope(str, enum.Enum):
    ALL = "ALL"
    CATEGORY = "CATEGORY"
    PRODUCT = "PRODUCT"


class TriggerType(str, enum.Enum):
    MANUAL = "MANUAL"
    SCHEDULED = "SCHEDULED"
    CHATBOT = "CHATBOT"


class RunStatus(str, enum.Enum):
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class AgentRun(Base, TimestampMixin):
    __tablename__ = "agent_run"

    run_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    scope: Mapped[RunScope] = mapped_column(
        SAEnum(RunScope, name="run_scope_enum"),
        nullable=False,
    )

    triggered_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("user.user_id"),
        nullable=True,
    )

    trigger_type: Mapped[TriggerType] = mapped_column(
        SAEnum(TriggerType, name="trigger_type_enum"),
        nullable=False,
    )

    status: Mapped[RunStatus] = mapped_column(
        SAEnum(RunStatus, name="run_status_enum"),
        nullable=False,
        default=RunStatus.RUNNING,
    )

    products_scanned: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    risks_detected: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    notifications_created: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=datetime.utcnow,
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Stores a list of per-SKU failures encountered during the scan, e.g.
    # [{"sku_id": "...", "reason": "No demand trend data available"}, ...]
    # Defaults to an empty list — most runs will have no errors at all.
    errors: Mapped[list | None] = mapped_column(
        JSON,
        nullable=False,
        default=list,
    )

    def __repr__(self) -> str:
        return (
            f"<AgentRun run_id={self.run_id} scope={self.scope} "
            f"status={self.status} scanned={self.products_scanned}>"
        )