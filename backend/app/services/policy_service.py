"""
app/services/policy_service.py
===============================
Handles all policy CRUD and RAG retrieval operations.

create_policy()            — saves metadata + generates chunk embeddings
get_policy()               — fetch one policy by ID
get_all_policies()         — list all
retrieve_relevant_chunks() — vector similarity search over stored chunks
"""
from __future__ import annotations

import logging
import uuid as _uuid
from typing import Any, Optional

from sqlalchemy.orm import Session
from sqlalchemy import text

from app.models.policy_document import PolicyDocument
from app.models.policy_chunk import PolicyChunk
from app.schemas.policy import PolicyDocumentCreate
from uuid import UUID

logger = logging.getLogger("app.services.policy_service")


class PolicyService:

    # ── Create ────────────────────────────────────────────────────────────────

    @staticmethod
    def create_policy(
        db: Session,
        policy_data: PolicyDocumentCreate,
        current_user_id: UUID,
    ) -> PolicyDocument:
        """
        Save policy metadata to policy_document.
        If *content* is provided, chunk and embed it and save to
        policy_document_chunks so the RAG query endpoint can retrieve it.
        """
        logger.info(
            "User %s creating policy '%s'", current_user_id, policy_data.title
        )
        try:
            db_policy = PolicyDocument(
                title=policy_data.title,
                file_type=policy_data.file_type,
                scope=policy_data.scope,
                scope_ref_id=policy_data.scope_ref_id,
                is_active=policy_data.is_active,
                uploaded_by=current_user_id,
            )
            db.add(db_policy)
            db.commit()
            db.refresh(db_policy)
            logger.info("Policy metadata saved: %s", db_policy.policy_id)
        except Exception as exc:
            logger.error("Failed to save policy metadata: %s", exc)
            db.rollback()
            raise

        # ── Chunking + Embedding (best-effort; failure doesn't break create) ──
        content = getattr(policy_data, "content", None)
        if content:
            PolicyService._index_chunks(db, db_policy.policy_id, content)

        return db_policy

    @staticmethod
    def _index_chunks(
        db: Session,
        policy_id: UUID,
        content: str,
    ) -> int:
        """
        Internal: split *content* into chunks, embed each, and persist.
        Returns the number of chunks successfully indexed.
        """
        # Import here to avoid circular imports at module level
        from app.utils.embeddings import chunk_text, generate_embedding

        chunks = chunk_text(content)
        if not chunks:
            logger.warning("No chunks generated for policy %s", policy_id)
            return 0

        indexed = 0
        for i, chunk_content in enumerate(chunks):
            embedding = generate_embedding(chunk_content)
            if embedding is None:
                logger.warning(
                    "Embedding failed for chunk %d of policy %s — skipping",
                    i, policy_id,
                )
                continue
            db_chunk = PolicyChunk(
                chunk_id=_uuid.uuid4(),
                policy_id=policy_id,
                chunk_index=i,
                text_content=chunk_content,
                embedding=embedding,
            )
            db.add(db_chunk)
            indexed += 1

        if indexed:
            try:
                db.commit()
                logger.info(
                    "Indexed %d/%d chunks for policy %s", indexed, len(chunks), policy_id
                )
            except Exception as exc:
                db.rollback()
                logger.error("Failed to persist chunks for policy %s: %s", policy_id, exc)
                indexed = 0

        return indexed

    # ── Read ─────────────────────────────────────────────────────────────────

    @staticmethod
    def get_policy(db: Session, policy_id: UUID) -> Optional[PolicyDocument]:
        logger.info("Fetching policy metadata for ID: %s", policy_id)
        return (
            db.query(PolicyDocument)
            .filter(PolicyDocument.policy_id == policy_id)
            .first()
        )

    @staticmethod
    def get_all_policies(
        db: Session, skip: int = 0, limit: int = 100
    ) -> list[PolicyDocument]:
        logger.info("Listing policies: skip=%d limit=%d", skip, limit)
        return db.query(PolicyDocument).offset(skip).limit(limit).all()

    # ── RAG Retrieval ────────────────────────────────────────────────────────

    @staticmethod
    def retrieve_relevant_chunks(
        db: Session,
        category: str,
        supplier_id: _uuid.UUID,
    ) -> list[dict[str, Any]]:
        """
        Retrieve the most relevant policy chunks for a given category
        and supplier using pgvector cosine-similarity search.

        The query text combines the category name with a short description
        so the embedding captures the procurement context.

        Falls back to an empty list on any error so the agent loop
        is never blocked by RAG failures.
        """
        from app.utils.embeddings import generate_query_embedding

        query_text = (
            f"Inventory replenishment policy for category: {category}. "
            f"Supplier ID: {supplier_id}."
        )
        logger.info(
            "RAG query: category=%s supplier_id=%s", category, supplier_id
        )

        query_embedding = generate_query_embedding(query_text)
        if query_embedding is None:
            logger.warning(
                "Could not generate query embedding — falling back to text search"
            )
            return PolicyService._text_fallback_chunks(db, supplier_id)

        try:
            # pgvector cosine distance operator: <=>
            # 1 - distance = cosine similarity (higher = more similar)
            embedding_str = "[" + ",".join(str(v) for v in query_embedding) + "]"
            
            with db.begin_nested():
                rows = db.execute(
                    text("""
                        SELECT
                            pc.chunk_id,
                            pc.text_content,
                            pd.policy_id,
                            1 - (pc.embedding <=> CAST(:qemb AS vector)) AS score
                        FROM policy_document_chunks pc
                        JOIN policy_document pd ON pc.policy_id = pd.policy_id
                        WHERE pd.is_active = true
                          AND (
                              pd.scope = 'GLOBAL'
                              OR (pd.scope = 'SUPPLIER'
                                  AND pd.scope_ref_id = CAST(:sid AS uuid))
                          )
                        ORDER BY pc.embedding <=> CAST(:qemb AS vector)
                        LIMIT 5
                    """),
                    {"qemb": embedding_str, "sid": str(supplier_id)},
                ).fetchall()

            chunks = [
                {
                    "chunk_id": str(row[0]),
                    "text": row[1],
                    "source_policy_id": str(row[2]),
                    "score": float(row[3]),
                }
                for row in rows
            ]
            logger.info("Vector search returned %d chunk(s)", len(chunks))
            return chunks

        except Exception as exc:
            logger.warning("Vector search failed: %s — falling back", exc)
            return PolicyService._text_fallback_chunks(db, supplier_id)

    @staticmethod
    def _text_fallback_chunks(
        db: Session,
        supplier_id: _uuid.UUID,
    ) -> list[dict[str, Any]]:
        """
        Plain SQL fallback when vector search isn't available.
        Returns the newest active chunks (up to 5) without ranking.
        """
        try:
            with db.begin_nested():
                rows = db.execute(
                    text("""
                        SELECT pc.chunk_id, pc.text_content, pd.policy_id
                        FROM policy_document_chunks pc
                        JOIN policy_document pd ON pc.policy_id = pd.policy_id
                        WHERE pd.is_active = true
                          AND (
                              pd.scope = 'GLOBAL'
                              OR (pd.scope = 'SUPPLIER'
                                  AND pd.scope_ref_id = :sid::uuid)
                          )
                        ORDER BY pc.chunk_index
                        LIMIT 5
                    """),
                    {"sid": str(supplier_id)},
                ).fetchall()

            return [
                {
                    "chunk_id": str(row[0]),
                    "text": row[1],
                    "source_policy_id": str(row[2]),
                    "score": 1.0,
                }
                for row in rows
            ]
        except Exception as exc:
            logger.warning("Text fallback also failed: %s", exc)
            return []