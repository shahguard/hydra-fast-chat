"""
HYDRA Cost Estimator (Phase 18)
================================
Calculates estimated token usage and provider costs without fabricating pricing data.
"""

from typing import Tuple, Union


def estimate_tokens(text: str) -> int:
    """Approximate token count based on standard ~4 characters per token heuristic."""
    if not text:
        return 0
    return max(1, len(text) // 4)


def estimate_cost(provider: str, model: str, tokens_in: int, tokens_out: int) -> Union[float, str]:
    """
    Estimate request cost in USD.
    Returns 0.0 for explicitly free models, or 'unknown' for unverified pricing tiers.
    """
    p_lower = provider.lower()
    m_lower = model.lower()

    # Local Ollama or native local GGUF models are zero API cost
    if p_lower in ("ollama", "local", "gguf"):
        return 0.0

    # OpenRouter explicit free tier models
    if ":free" in m_lower:
        return 0.0

    # Google Gemini free tier endpoints
    if p_lower == "google" and ("flash" in m_lower or "exp" in m_lower):
        return 0.0

    # Known standard pricing heuristics (per 1M tokens)
    if "claude-3-5-sonnet" in m_lower:
        return round((tokens_in * 3.0 + tokens_out * 15.0) / 1_000_000, 6)
    if "gpt-4o" in m_lower:
        return round((tokens_in * 2.5 + tokens_out * 10.0) / 1_000_000, 6)
    if "deepseek-chat" in m_lower:
        return round((tokens_in * 0.14 + tokens_out * 0.28) / 1_000_000, 6)

    return "unknown"
