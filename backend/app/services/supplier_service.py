from __future__ import annotations

import logging
from sqlalchemy.orm import Session
from fastapi import HTTPException, status
from uuid import UUID
from app.models.supplier import Supplier
from app.schemas.supplier import (
    SupplierCreate, SupplierUpdate,
    SupplierResponse, SupplierListResponse
)

logger = logging.getLogger(__name__)


def get_supplier(db: Session, supplier_id: UUID) -> SupplierResponse:
    logger.debug("Fetching supplier id=%s", supplier_id)
    supplier = db.query(Supplier).filter(Supplier.supplier_id == supplier_id).first()
    if not supplier:
        logger.warning("Supplier not found id=%s", supplier_id)
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Supplier {supplier_id} not found.",
        )
    return SupplierResponse.model_validate(supplier)


def list_suppliers(db: Session, skip: int = 0, limit: int = 20,
                   active_only: bool = True) -> SupplierListResponse:
    logger.debug("Listing suppliers skip=%s limit=%s active_only=%s", skip, limit, active_only)
    query = db.query(Supplier)
    if active_only:
        query = query.filter(Supplier.is_active == True)
    total = query.count()
    items = query.offset(skip).limit(limit).all()
    logger.info("Listed %s suppliers", len(items))
    return SupplierListResponse(
        total=total,
        items=[SupplierResponse.model_validate(s) for s in items],
    )


def create_supplier(db: Session, payload: SupplierCreate) -> SupplierResponse:
    logger.debug("Creating supplier name=%s", payload.name)
    existing = db.query(Supplier).filter(Supplier.name.ilike(payload.name)).first()
    if existing:
        logger.warning("Duplicate supplier creation attempt name=%s", payload.name)
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"A supplier named '{payload.name}' already exists.",
        )
    supplier = Supplier(**payload.model_dump())
    db.add(supplier)
    db.commit()
    db.refresh(supplier)
    logger.info("Created supplier id=%s name=%s", supplier.supplier_id, supplier.name)
    return SupplierResponse.model_validate(supplier)


def update_supplier(db: Session, supplier_id: UUID,
                    payload: SupplierUpdate) -> SupplierResponse:
    logger.debug("Updating supplier id=%s payload=%s", supplier_id, payload.model_dump(exclude_unset=True))
    supplier = db.query(Supplier).filter(Supplier.supplier_id == supplier_id).first()
    if not supplier:
        logger.warning("Supplier update failed; not found id=%s", supplier_id)
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Supplier {supplier_id} not found.",
        )
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(supplier, field, value)
    db.commit()
    db.refresh(supplier)
    logger.info("Updated supplier id=%s", supplier_id)
    return SupplierResponse.model_validate(supplier)


def delete_supplier(db: Session, supplier_id: UUID) -> None:
    supplier = db.query(Supplier).filter(Supplier.supplier_id == supplier_id).first()
    if not supplier:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Supplier {supplier_id} not found.",
        )
    supplier.is_active = False
    db.commit()