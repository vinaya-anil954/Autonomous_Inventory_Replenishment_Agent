import os
import logging
from sqlalchemy.orm import Session
from sqlalchemy import text
from google import genai
from google.genai import types
from typing import List, Dict, Any

logger = logging.getLogger("app.services.vector_service")

# Initialize Gemini Client (automatically uses GEMINI_API_KEY from environment)
ai_client = genai.Client()

class VectorService:
    @staticmethod
    def get_gemini_embedding(text_content: str) -> List[float]:
        """Generates a 768-dimensional embedding from Gemini."""
        try:
            response = ai_client.models.embed_content(
                model="text-embedding-004",
                contents=text_content
            )
            return response.embeddings[0].values
        except Exception as e:
            logger.error(f"Gemini embedding generation failed: {str(e)}")
            raise e

    @staticmethod
    def search_policy_chunks(db: Session, query_text: str, match_threshold: float = 0.60, match_count: int = 5) -> List[Dict[str, Any]]:
        """Calls the custom Supabase RPC match_policy_chunks function via SQLAlchemy."""
        try:
            # 1. Turn query text into coordinates
            query_vector = VectorService.get_gemini_embedding(query_text)

            # 2. Call the match_policy_chunks function you built in Supabase
            query = text("""
                SELECT chunk_id, policy_id, text_content, similarity
                FROM match_policy_chunks(:query_embedding, :match_threshold, :match_count);
            """)

            result = db.execute(query, {
                "query_embedding": query_vector,
                "match_threshold": match_threshold,
                "match_count": match_count
            }).mappings().all()

            # 3. Format into a consistent payload for your services
            formatted_results = []
            for row in result:
                formatted_results.append({
                    "chunk_id": row["chunk_id"],
                    "text": row["text_content"],
                    "score": float(row["similarity"]),
                    "source_policy_id": row["policy_id"]
                })
            return formatted_results

        except Exception as e:
            logger.error(f"Vector search execution error: {str(e)}")
            return []