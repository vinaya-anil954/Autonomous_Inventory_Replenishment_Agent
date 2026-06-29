import logging
import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.services.policy_service import PolicyService

logger = logging.getLogger("app.integrations.rag_client")


def retrieve_policy_chunks(
    db: Session,
    category: str,
    supplier_id: uuid.UUID,
) -> list[dict[str, Any]]:
    """
    Wrapper around Member 5's RAG retrieval interface
    (PolicyService.retrieve_relevant_chunks).

    Returns a list of chunk dicts: {chunk_id, text, score, source_policy_id}
    Returns an empty list if retrieval fails for any reason — this is
    intentional. As of now, Member 5's vector database is still being
    set up, so failures here are EXPECTED, not bugs. The agent loop
    treats RAG context as optional, not required, for risk calculation.
    """
    logger.info(
        f"Requesting policy chunks for category='{category}', supplier_id={supplier_id}"
    )
    try:
        # We use a savepoint (begin_nested) because Member 5's vector DB
        # might not be fully seeded. If the query raises a DB error, the
        # savepoint cleanly rolls back just this sub-transaction so the
        # rest of the agent scan can continue without an aborted connection.
        with db.begin_nested():
            chunks = PolicyService.retrieve_relevant_chunks(
                db=db,
                category=category,
                supplier_id=supplier_id,
            )
        logger.info(f"Retrieved {len(chunks)} policy chunk(s) for supplier_id={supplier_id}")
        return chunks
    except Exception as exc:
        logger.warning(
            f"RAG retrieval failed for category='{category}', supplier_id={supplier_id}: {exc}"
        )
        return []