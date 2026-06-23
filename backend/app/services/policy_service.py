import logging
from sqlalchemy.orm import Session
from app.models.policy_document import PolicyDocument
from app.schemas.policy import PolicyDocumentCreate
from uuid import UUID
from typing import Optional

logger = logging.getLogger("app.services.policy_service")

class PolicyService:
    @staticmethod
    def create_policy(db: Session, policy_data: PolicyDocumentCreate, current_user_id: UUID) -> PolicyDocument:
        logger.info(f"User {current_user_id} is attempting to create policy: '{policy_data.title}'")
        try:
            db_policy = PolicyDocument(
                title=policy_data.title,
                file_type=policy_data.file_type,
                scope=policy_data.scope,
                scope_ref_id=policy_data.scope_ref_id,
                is_active=policy_data.is_active,
                uploaded_by=current_user_id
            )
            db.add(db_policy)
            db.commit()
            db.refresh(db_policy)
            logger.info(f"Successfully created policy with ID: {db_policy.policy_id}")
            return db_policy
        except Exception as e:
            logger.error(f"Failed to create policy '{policy_data.title}': {str(e)}")
            db.rollback()
            raise e

    @staticmethod
    def get_policy(db: Session, policy_id: UUID) -> Optional[PolicyDocument]:
        logger.info(f"Fetching policy metadata details for ID: {policy_id}")
        return db.query(PolicyDocument).filter(PolicyDocument.policy_id == policy_id).first()

    @staticmethod
    def get_all_policies(db: Session, skip: int = 0, limit: int = 100) -> list[PolicyDocument]:
        logger.info(f"Fetching bulk policy list parameters: skip={skip}, limit={limit}")
        return db.query(PolicyDocument).offset(skip).limit(limit).all()