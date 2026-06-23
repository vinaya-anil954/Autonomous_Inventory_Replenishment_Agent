import logging
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from uuid import UUID
from app.database import get_db
from app.core.response import success_response, error_response
from app.schemas.policy import PolicyDocumentCreate, PolicyDocumentResponse
from app.services.policy_service import PolicyService

logger = logging.getLogger("app.routers.policies")
router = APIRouter(prefix="/policies", tags=["Policies"])

@router.post("/", status_code=status.HTTP_201_CREATED)
def create_policy(policy_in: PolicyDocumentCreate, db: Session = Depends(get_db)):
    # In a real app, current_user_id comes from your auth dependency
    # Using a dummy system UUID for now to make the service function work
    dummy_user_id = UUID("00000000-0000-0000-0000-000000000000")
    
    logger.info(f"Received request to create policy document: '{policy_in.title}'")
    try:
        new_policy = PolicyService.create_policy(db=db, policy_data=policy_in, current_user_id=dummy_user_id)
        # Convert database model properties to a valid dictionary matching our response schema structure
        data_payload = PolicyDocumentResponse.from_orm(new_policy).dict()
        return success_response(data=data_payload, status_code=201)
    except Exception as e:
        logger.error(f"Router failed to create policy document: {str(e)}")
        return error_response(message="Could not save policy document.", status_code=400)

@router.get("/{policy_id}")
def get_policy(policy_id: UUID, db: Session = Depends(get_db)):
    logger.info(f"Received request to fetch policy metadata details for ID: {policy_id}")
    policy = PolicyService.get_policy(db=db, policy_id=policy_id)
    if not policy:
        logger.warning(f"Policy metadata document with ID {policy_id} not found")
        return error_response(message="Policy document metadata not found.", status_code=404)
    
    data_payload = PolicyDocumentResponse.from_orm(policy).dict()
    return success_response(data=data_payload)

@router.get("/")
def get_all_policies(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    logger.info(f"Received request to fetch bulk policy metadata list")
    policies = PolicyService.get_all_policies(db=db, skip=skip, limit=limit)
    data_payload = [PolicyDocumentResponse.from_orm(p).dict() for p in policies]
    return success_response(data=data_payload)