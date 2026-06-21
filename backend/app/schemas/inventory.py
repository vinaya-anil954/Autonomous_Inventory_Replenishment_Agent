from pydantic import BaseModel
from uuid import UUID


class InventoryCreate(BaseModel):
    sku_id: UUID
    current_stock: int


class InventoryUpdate(BaseModel):
    current_stock: int


class InventoryResponse(BaseModel):
    inventory_id: UUID
    sku_id: UUID
    current_stock: int

    class Config:
        from_attributes = True