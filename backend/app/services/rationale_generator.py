import logging

from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.prompts import ChatPromptTemplate

from app.config import settings

logger = logging.getLogger("app.services.rationale_generator")


_PROMPT = ChatPromptTemplate.from_template(
    """You are writing a short, plain-English explanation for an inventory
manager. Explain why this product was flagged as a stockout risk, and
justify the recommended reorder quantity. Be concise — 2-3 sentences max.
Do not invent numbers that are not given to you below.

Current stock: {current_stock}
Average daily demand: {avg_daily_demand}
Lead time (days): {lead_time_days}
Effective safe stock: {effective_safe_stock}
Projected stock at reorder point: {projected_stock}
Recommended reorder quantity: {recommended_qty}
Relevant policy context: {policy_context}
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
            temperature=0.2,
        )
    return _llm


def _build_fallback_rationale(
    projected_stock: float,
    effective_safe_stock: float,
    recommended_qty: int,
) -> str:
    """
    The original deterministic template. Used if the LLM call fails
    for any reason (missing API key, network issue, rate limit, etc.)
    so a notification is NEVER left without a rationale.
    """
    return (
        f"Projected stock ({round(projected_stock)}) is at or below "
        f"effective safe stock ({effective_safe_stock}). "
        f"Recommended reorder quantity: {recommended_qty}."
    )


def generate_rationale(
    current_stock: float,
    avg_daily_demand: float,
    lead_time_days: int,
    effective_safe_stock: float,
    projected_stock: float,
    recommended_qty: int,
    policy_chunks: list[dict],
) -> str:
    """
    Generates a natural-language rationale for a flagged stockout risk.

    Falls back to a plain template (never raises, never blocks the scan)
    if the LLM call fails for any reason — the numbers/decision were
    already finalized before this is called, so a failure here should
    only affect the *wording*, never the notification itself.
    """
    policy_context = (
        "; ".join(chunk.get("text", "") for chunk in policy_chunks)
        if policy_chunks
        else "None available"
    )

    try:
        llm = _get_llm()
        chain = _PROMPT | llm
        result = chain.invoke(
            {
                "current_stock": current_stock,
                "avg_daily_demand": avg_daily_demand,
                "lead_time_days": lead_time_days,
                "effective_safe_stock": effective_safe_stock,
                "projected_stock": round(projected_stock),
                "recommended_qty": recommended_qty,
                "policy_context": policy_context,
            }
        )
        text = result.content.strip()
        logger.info("Generated LLM rationale successfully")
        return text

    except Exception as exc:
        logger.warning(f"LLM rationale generation failed, using fallback template: {exc}")
        return _build_fallback_rationale(
            projected_stock=projected_stock,
            effective_safe_stock=effective_safe_stock,
            recommended_qty=recommended_qty,
        )