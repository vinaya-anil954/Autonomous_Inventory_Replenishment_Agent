from pydantic import BaseModel
from uuid import UUID


class ProductCreate(BaseModel):
    sku: str
    name: str
    category: str
    supplier_id: UUID
    unit_price: float
    unit_of_measure: str


class ProductResponse(ProductCreate):
    product_id: UUID

    class Config:
        from_attributes = True