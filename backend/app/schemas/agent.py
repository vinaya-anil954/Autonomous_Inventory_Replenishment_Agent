import uuid
from datetime import datetime
from typing import Optional, List

from pydantic import BaseModel, ConfigDict, Field

from app.models.agent_run import RunScope, TriggerType, RunStatus


class AgentRunCreateRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    scope: RunScope = Field(default=RunScope.ALL, alias="scope")
    category: Optional[str] = Field(default=None, alias="category")
    product_id: Optional[uuid.UUID] = Field(default=None, alias="productId")


class AgentRunInitiatedResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True, from_attributes=True, by_alias=True)

    run_id: uuid.UUID = Field(alias="runId")
    scope: RunScope = Field(alias="scope")
    trigger_type: TriggerType = Field(alias="triggerType")
    status: RunStatus = Field(alias="status")
    started_at: datetime = Field(alias="startedAt")


class AgentRunErrorEntry(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    sku_id: uuid.UUID = Field(alias="skuId")
    reason: str = Field(alias="reason")


class AgentRunReportResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True, from_attributes=True, by_alias=True)

    run_id: uuid.UUID = Field(alias="runId")
    scope: RunScope = Field(alias="scope")
    trigger_type: TriggerType = Field(alias="triggerType")
    status: RunStatus = Field(alias="status")
    products_scanned: int = Field(alias="productsScanned")
    risks_detected: int = Field(alias="risksDetected")
    notifications_created: int = Field(alias="notificationsGenerated")
    started_at: datetime = Field(alias="startedAt")
    completed_at: Optional[datetime] = Field(default=None, alias="completedAt")
    errors: List[AgentRunErrorEntry] = Field(default_factory=list, alias="errors")