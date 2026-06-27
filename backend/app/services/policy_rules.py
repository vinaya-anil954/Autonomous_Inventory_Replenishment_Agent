import logging
import json

from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.prompts import ChatPromptTemplate

from app.config import settings

logger = logging.getLogger("app.services.policy_rules")


# The prompt is deliberately strict: we want ONLY a JSON number back,
# or null if no rule applies. We do NOT want the LLM to make the final
# safe-stock decision — only to extract a number FROM the text, if one
# exists. The actual comparison/decision still happens in plain Python
# (see apply_policy_minimum() in agent_service.py).
_PROMPT = ChatPromptTemplate.from_template(
    """You are extracting a single fact from company policy text.

Read the policy text below. If it states a minimum safe stock quantity
that applies to the category "{category}", return that number.
If no such rule is mentioned, return null.

Respond with ONLY valid JSON in this exact shape, nothing else:
{{"minimum_safe_stock": <number or null>}}

Policy text:
{policy_text}
"""
)

_llm = None  # lazily created, see _get_llm()


def _get_llm() -> ChatGoogleGenerativeAI:
    """
    Creates the Gemini client once and reuses it across calls.
    Lazy init so importing this module doesn't fail if GOOGLE_API_KEY
    isn't set yet (e.g. running unit tests that never call this).
    """
    global _llm
    if _llm is None:
        _llm = ChatGoogleGenerativeAI(
            model="gemini-1.5-flash",
            google_api_key=settings.GOOGLE_API_KEY,
            temperature=0,  # we want consistent extraction, not creativity
        )
    return _llm


def extract_safe_stock_minimum(
    policy_chunks: list[dict],
    category: str,
) -> float | None:
    """
    Reads the retrieved policy chunks (from Member 5's RAG interface)
    and asks the LLM to extract a minimum safe-stock number, if the
    policy text actually states one for this category.

    Returns:
      - a number, if a relevant rule was found in the text
      - None, if no policy chunks were retrieved, no rule applies,
        the LLM's answer can't be parsed, or the LLM call fails for
        any reason (missing API key, network issue, etc.)

    This function NEVER raises — a failure here should never block
    the rest of the scan. It only ever returns a number or None.
    """
    if not policy_chunks:
        # Nothing to read — no policy was retrieved for this product.
        return None

    # Combine all retrieved chunks into one block of text for the LLM
    # to read. Each chunk is a dict like {chunk_id, text, score, ...}.
    combined_text = "\n---\n".join(chunk.get("text", "") for chunk in policy_chunks)

    if not combined_text.strip():
        return None

    try:
        llm = _get_llm()
        chain = _PROMPT | llm
        result = chain.invoke(
            {
                "category": category,
                "policy_text": combined_text,
            }
        )

        raw_text = result.content.strip()

        # The LLM is asked to return ONLY JSON, but we defensively
        # strip markdown code fences in case it adds them anyway.
        if raw_text.startswith("```"):
            raw_text = raw_text.strip("`").removeprefix("json").strip()

        parsed = json.loads(raw_text)
        minimum = parsed.get("minimum_safe_stock")

        if minimum is None:
            logger.info(f"No policy minimum found for category='{category}'")
            return None

        logger.info(f"Extracted policy minimum={minimum} for category='{category}'")
        return float(minimum)

    except Exception as exc:
        # Covers: missing API key, network failure, malformed JSON
        # response, or anything else unexpected. We log it and move
        # on — a failed extraction just means "no policy adjustment
        # this time," never a crash.
        logger.warning(
            f"Policy minimum extraction failed for category='{category}': {exc}"
        )
        return None