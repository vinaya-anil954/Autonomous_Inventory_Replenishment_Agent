import logging
from sqlalchemy.orm import Session
from app.models.policy_document import PolicyDocument
from app.models.policy_chunk import PolicyChunk
from app.schemas.policy import PolicyDocumentCreate
from app.services.vector_service import VectorService  # <-- Integrated
from uuid import UUID, uuid4
from typing import Optional, List, Dict, Any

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

    @staticmethod
    def chunk_text(text: str, chunk_size: int = 500, overlap: int = 50) -> List[str]:
        words = text.split()
        chunks = []
        for i in range(0, len(words), chunk_size - overlap):
            chunk = " ".join(words[i:i + chunk_size])
            chunks.append(chunk)
            if i + chunk_size >= len(words):
                break
        return chunks

    @staticmethod
    def index_policy_text(db: Session, policy_id: UUID, raw_text: str) -> int:
        """Chunks policy and writes Gemini vectors straight to Supabase."""
        try:
            text_chunks = PolicyService.chunk_text(raw_text)
            for index, text_str in enumerate(text_chunks):
                # Using Gemini embeddings instead of OpenAI
                vector_embedding = VectorService.get_gemini_embedding(text_str)
                
                chunk_record = PolicyChunk(
                    chunk_id=uuid4(),
                    policy_id=policy_id,
                    chunk_index=index,
                    text_content=text_str,
                    embedding=vector_embedding
                )
                db.add(chunk_record)
            db.commit()
            return len(text_chunks)
        except Exception as e:
            db.rollback()
            logger.error(f"Failed indexing text for policy {policy_id}: {str(e)}")
            raise e

    @staticmethod
    def retrieve_relevant_chunks(db: Session, category: str, supplier_id: UUID) -> List[Dict[str, Any]]:
        """Queries database semantic context via the optimized Supabase HNSW search mechanism."""
        query_text = f"Category: {category} Supplier: {supplier_id}"
        # Delegates search natively to your HNSW vector index
        return VectorService.search_policy_chunks(db, query_text=query_text, match_count=5)