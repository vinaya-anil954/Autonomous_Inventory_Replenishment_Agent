"""
app/utils/embeddings.py
=======================
Chunking and embedding utilities for the RAG policy pipeline.

Uses Google's text-embedding-004 model (768-dim vectors).
Designed to be called from PolicyService.create_policy() after
the policy metadata record is saved.
"""
from __future__ import annotations

import logging
import re
from typing import Optional

import google.generativeai as genai

from app.config import settings

logger = logging.getLogger("app.utils.embeddings")

# ── Configure once at module import ──────────────────────────────────────────
genai.configure(api_key=settings.GOOGLE_API_KEY)

# google-generativeai 0.8.x uses v1beta API.
# Available embedding models: gemini-embedding-001, gemini-embedding-2.
# We use output_dimensionality=768 to keep vectors compact (default is 3072).
EMBEDDING_MODEL = "models/gemini-embedding-001"
EMBEDDING_DIM = 768


def chunk_text(text: str, max_chars: int = 500, overlap: int = 50) -> list[str]:
    """
    Split *text* into overlapping chunks suitable for embedding.

    Strategy:
    1. Split on sentence boundaries (. ! ?)
    2. Accumulate sentences into chunks up to *max_chars*
    3. Each new chunk starts with the last sentence of the previous
       chunk for context (overlap).
    """
    # Split into sentences; keep the delimiter attached
    sentences = re.split(r"(?<=[.!?])\s+", text.strip())
    sentences = [s.strip() for s in sentences if s.strip()]

    if not sentences:
        return []

    chunks: list[str] = []
    current: list[str] = []
    current_len = 0

    for sentence in sentences:
        s_len = len(sentence)
        if current_len + s_len > max_chars and current:
            chunks.append(" ".join(current))
            # Overlap: keep last sentence(s) within overlap budget
            overlap_sents: list[str] = []
            overlap_len = 0
            for s in reversed(current):
                if overlap_len + len(s) <= overlap:
                    overlap_sents.insert(0, s)
                    overlap_len += len(s)
                else:
                    break
            current = overlap_sents
            current_len = overlap_len

        current.append(sentence)
        current_len += s_len

    if current:
        chunks.append(" ".join(current))

    return chunks


def generate_embedding(text: str) -> Optional[list[float]]:
    """
    Call Google's Gemini embedding API and return a 768-dim float list.
    Returns None on failure so callers can skip chunk storage gracefully.
    """
    try:
        result = genai.embed_content(
            model=EMBEDDING_MODEL,
            content=text,
            task_type="retrieval_document",
            output_dimensionality=EMBEDDING_DIM,
        )
        embedding: list[float] = result["embedding"]
        if len(embedding) != EMBEDDING_DIM:
            logger.warning(
                "Expected %d-dim embedding, got %d — skipping chunk.",
                EMBEDDING_DIM, len(embedding),
            )
            return None
        return embedding
    except Exception as exc:
        logger.warning("Embedding generation failed: %s", exc)
        return None


def generate_query_embedding(text: str) -> Optional[list[float]]:
    """
    Same as generate_embedding but uses task_type='retrieval_query'
    so the vector is optimised for similarity search at query time.
    """
    try:
        result = genai.embed_content(
            model=EMBEDDING_MODEL,
            content=text,
            task_type="retrieval_query",
            output_dimensionality=EMBEDDING_DIM,
        )
        return result["embedding"]
    except Exception as exc:
        logger.warning("Query embedding generation failed: %s", exc)
        return None
