from __future__ import annotations

from sqlalchemy.orm import Session
from fastapi import HTTPException, status

from app.models.supplier import Supplier
from app.schemas.supplier import (
    SupplierCreate, SupplierUpdate,
    SupplierResponse, SupplierListResponse
)


def get_supplier(db: Session, supplier_id: int) -> SupplierResponse:
    supplier = db.query(Supplier).filter(Supplier.id == supplier_id).first()
    if not supplier:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Supplier {supplier_id} not found.",
        )
    return SupplierResponse.model_validate(supplier)


def list_suppliers(db: Session, skip: int = 0, limit: int = 20,
                   active_only: bool = True) -> SupplierListResponse:
    query = db.query(Supplier)
    if active_only:
        query = query.filter(Supplier.is_active == True)
    total = query.count()
    items = query.offset(skip).limit(limit).all()
    return SupplierListResponse(
        total=total,
        items=[SupplierResponse.model_validate(s) for s in items],
    )


def create_supplier(db: Session, payload: SupplierCreate) -> SupplierResponse:
    existing = db.query(Supplier).filter(Supplier.name.ilike(payload.name)).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"A supplier named '{payload.name}' already exists.",
        )
    supplier = Supplier(**payload.model_dump())
    db.add(supplier)
    db.commit()
    db.refresh(supplier)
    return SupplierResponse.model_validate(supplier)


def update_supplier(db: Session, supplier_id: int,
                    payload: SupplierUpdate) -> SupplierResponse:
    supplier = db.query(Supplier).filter(Supplier.id == supplier_id).first()
    if not supplier:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Supplier {supplier_id} not found.",
        )
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(supplier, field, value)
    db.commit()
    db.refresh(supplier)
    return SupplierResponse.model_validate(supplier)


def delete_supplier(db: Session, supplier_id: int) -> None:
    supplier = db.query(Supplier).filter(Supplier.id == supplier_id).first()
    if not supplier:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Supplier {supplier_id} not found.",
        )
    supplier.is_active = False
    db.commit()