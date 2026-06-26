import logging
from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session
from uuid import UUID
from app.database import get_db
from app.core.response import success_response, error_response
from app.schemas.policy import (
    PolicyDocumentCreate, 
    PolicyDocumentResponse, 
    RAGQueryRequest, 
    PolicyChunkResponse
)
from app.services.policy_service import PolicyService

logger = logging.getLogger("app.routers.policies")
router = APIRouter(prefix="/policies", tags=["Policies"])

@router.post("/", status_code=status.HTTP_201_CREATED)
def create_policy(policy_in: PolicyDocumentCreate, db: Session = Depends(get_db)):
    # Explicitly using the static User ID placeholder provided in your original template
    dummy_user_id = UUID("00000000-0000-0000-0000-000000000000")
    logger.info(f"Received request to create policy document record: '{policy_in.title}'")
    try:
        new_policy = PolicyService.create_policy(db=db, policy_data=policy_in, current_user_id=dummy_user_id)
        
        # Upgraded to utilize current Pydantic version formatting standard matching your chatbot router
        data_payload = PolicyDocumentResponse.model_validate(new_policy).model_dump()
        return success_response(data=data_payload, status_code=201)
    except Exception as e:
        logger.error(f"Router failed to create policy document record: {str(e)}")
        return error_response(message="Could not save policy document.", status_code=400)

@router.get("/{policy_id}")
def get_policy(policy_id: UUID, db: Session = Depends(get_db)):
    logger.info(f"Received request to fetch policy metadata details for ID: {policy_id}")
    policy = PolicyService.get_policy(db=db, policy_id=policy_id)
    if not policy:
        logger.warning(f"Policy metadata document with ID {policy_id} not found")
        return error_response(message="Policy document metadata not found.", status_code=404)
    
    data_payload = PolicyDocumentResponse.model_validate(policy).model_dump()
    return success_response(data=data_payload)

@router.get("/")
def get_all_policies(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    logger.info(f"Received request to fetch bulk policy metadata list")
    policies = PolicyService.get_all_policies(db=db, skip=skip, limit=limit)
    data_payload = [PolicyDocumentResponse.model_validate(p).model_dump() for p in policies]
    return success_response(data=data_payload)

@router.post("/query")
def query_policy_chunks(request_data: RAGQueryRequest, db: Session = Depends(get_db)):
    logger.info(f"Received request for semantic RAG query on category: {request_data.category}")
    try:
        # This routes down to VectorService, which generates a Gemini text-embedding-004 
        # vector and fires the custom 'match_policy_chunks' function inside Supabase
        matched_chunks = PolicyService.retrieve_relevant_chunks(
            db=db,
            category=request_data.category,
            supplier_id=request_data.supplier_id
        )
        
        # Processes list dictionaries safely returned from your backend service
        data_payload = [PolicyChunkResponse.model_validate(chunk).model_dump() for chunk in matched_chunks]
        return success_response(data=data_payload)
    except Exception as e:
        logger.error(f"Router failed executing vector RAG query: {str(e)}")
        return error_response(message="Could not execute semantic search query.", status_code=500)