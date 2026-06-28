from __future__ import annotations

import logging
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session
from uuid import UUID
from app.core.rbac import get_current_user, require_admin, require_manager, CurrentUser
from app.database import get_db
from app.schemas.supplier import (
    SupplierCreate, SupplierUpdate,
    SupplierResponse, SupplierListResponse,
)
from app.services import supplier_service

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/suppliers", tags=["Suppliers"])


@router.get("", response_model=SupplierListResponse)
def list_suppliers(
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    active_only: bool = Query(True),
    db: Session = Depends(get_db),
    _: CurrentUser = Depends(get_current_user),
):
    logger.info("List suppliers request skip=%s limit=%s active_only=%s", skip, limit, active_only)
    return supplier_service.list_suppliers(db, skip=skip, limit=limit, active_only=active_only)


@router.get("/{supplier_id}", response_model=SupplierResponse)
def get_supplier(
    supplier_id: UUID,
    db: Session = Depends(get_db),
    _: CurrentUser = Depends(get_current_user),
):
    logger.info("Get supplier request id=%s", supplier_id)
    return supplier_service.get_supplier(db, supplier_id)


@router.post("", response_model=SupplierResponse, status_code=status.HTTP_201_CREATED)
def create_supplier(
    payload: SupplierCreate,
    db: Session = Depends(get_db),
    _: CurrentUser = Depends(require_manager),
):
    logger.info("Create supplier request name=%s", payload.name)
    return supplier_service.create_supplier(db, payload)


@router.patch("/{supplier_id}", response_model=SupplierResponse)
def update_supplier(
    supplier_id: UUID,
    payload: SupplierUpdate,
    db: Session = Depends(get_db),
    _: CurrentUser = Depends(require_manager),
):
    logger.info("Update supplier request id=%s", supplier_id)
    return supplier_service.update_supplier(db, supplier_id, payload)


@router.delete("/{supplier_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_supplier(
    supplier_id: UUID,
    db: Session = Depends(get_db),
    _: CurrentUser = Depends(require_admin),
):
    logger.info("Delete supplier request id=%s", supplier_id)
    supplier_service.delete_supplier(db, supplier_id)