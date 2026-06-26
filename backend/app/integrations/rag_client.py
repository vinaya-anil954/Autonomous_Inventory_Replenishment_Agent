"""
app/integrations/rag_client.py

Handles text embedding generation using Google Gemini's text-embedding-004 model.
Supports multiple API keys with automatic fallback if one key fails.

Usage:
    from app.integrations.rag_client import get_embedding, get_embedding_async

    # Sync
    vector = get_embedding("some text")

    # Async
    vector = await get_embedding_async("some text")
"""

from __future__ import annotations

import asyncio
import logging
import os

import google.generativeai as genai

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# API key pool — each team member adds their own key to .env
# Keys that are missing or empty are automatically skipped
# ---------------------------------------------------------------------------
GEMINI_API_KEYS: list[str] = [
    k for k in [
        os.getenv("GEMINI_API_KEY_1"),
        os.getenv("GEMINI_API_KEY_2"),
        os.getenv("GEMINI_API_KEY_3"),
        os.getenv("GEMINI_API_KEY_4"),
        os.getenv("GEMINI_API_KEY_5"),
        os.getenv("GEMINI_API_KEY_6"),
    ]
    if k
]

EMBEDDING_MODEL = "models/text-embedding-004"
EMBEDDING_DIMENSIONS = 768


def get_embedding(text: str) -> list[float]:
    """
    Generate a 768-dimensional embedding vector for the given text.

    Tries each configured Gemini API key in order.
    Raises RuntimeError if all keys fail.

    Args:
        text: The input text to embed.

    Returns:
        A list of 768 floats representing the embedding.
    """
    if not GEMINI_API_KEYS:
        raise ValueError(
            "No Gemini API keys found. Add GEMINI_API_KEY_1 through "
            "GEMINI_API_KEY_6 to your .env file."
        )

    last_error: Exception | None = None

    for index, api_key in enumerate(GEMINI_API_KEYS, start=1):
        try:
            genai.configure(api_key=api_key)
            result = genai.embed_content(
                model=EMBEDDING_MODEL,
                content=text,
                task_type="retrieval_document",
            )
            logger.debug("Embedding generated successfully using API key %d.", index)
            return result["embedding"]

        except Exception as exc:  # noqa: BLE001
            logger.warning(
                "rag_client: API key %d failed with error: %s. Trying next key...",
                index,
                exc,
            )
            last_error = exc

    raise RuntimeError(
        f"All {len(GEMINI_API_KEYS)} Gemini API key(s) failed. "
        f"Last error: {last_error}"
    )


async def get_embedding_async(text: str) -> list[float]:
    """
    Async version of get_embedding. Runs the blocking Gemini call
    in a thread pool so it doesn't block the event loop.

    Args:
        text: The input text to embed.

    Returns:
        A list of 768 floats representing the embedding.
    """
    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(None, get_embedding, text)