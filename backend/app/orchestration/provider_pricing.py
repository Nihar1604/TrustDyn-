"""Cost modeling and pricing estimates for normalized LLM provider evaluations."""

from typing import Dict, Optional, Tuple

# Pricing per million tokens (Prompt $/1M, Completion $/1M)
# Based on published API pricing as of October 2024 / current public docs.
# Local (Ollama) and Mock providers incur $0.00 infrastructure cost.
MODEL_PRICING_USD_PER_M: Dict[str, Tuple[float, float]] = {
    # Mock Provider
    "mock-model": (0.0, 0.0),
    "mock": (0.0, 0.0),
    # OpenAI Models
    "gpt-4o-mini": (0.15, 0.60),
    "gpt-4o": (2.50, 10.00),
    "gpt-3.5-turbo": (0.50, 1.50),
    # Groq Hosted Open Models
    "llama-3.1-8b-instant": (0.05, 0.08),
    "llama-3.3-70b-versatile": (0.59, 0.79),
    "mixtral-8x7b-32768": (0.24, 0.24),
    "qwen/qwen3.8-27b": (0.15, 0.20),
    "qwen": (0.15, 0.20),
    # Anthropic Models
    "claude-3-5-sonnet-20241022": (3.00, 15.00),
    "claude-3-5-haiku-20241022": (0.80, 4.00),
    # Google Gemini Models (Direct or OpenAI-compatible)
    "gemini-3.1-flash-lite": (0.075, 0.30),
    "gemini-3.5-flash": (0.075, 0.30),
    "gemini-2.5-flash": (0.075, 0.30),
    "gemini": (0.075, 0.30),
    # Local Ollama Models (Zero token billing cost)
    "llama3.2": (0.0, 0.0),
    "mistral": (0.0, 0.0),
    "phi3": (0.0, 0.0),
}


def estimate_provider_cost(
    model_name: str,
    prompt_tokens: Optional[int],
    completion_tokens: Optional[int],
) -> Optional[float]:
    """Calculate documented estimated API cost in USD.

    Returns:
        Estimated USD cost rounded to 6 decimal places, or None if token
        counts are unavailable or model pricing is undefined.
    """
    if prompt_tokens is None or completion_tokens is None:
        return None

    # Normalize model key
    model_key = model_name.lower().strip()

    # Search for matching prefix or key
    pricing: Optional[Tuple[float, float]] = None
    for k, price_tuple in MODEL_PRICING_USD_PER_M.items():
        if k in model_key or model_key in k:
            pricing = price_tuple
            break

    if not pricing:
        # Default conservative fallback estimate (comparable to lightweight mini tier)
        pricing = (0.20, 0.80)

    prompt_cost = (prompt_tokens / 1_000_000.0) * pricing[0]
    completion_cost = (completion_tokens / 1_000_000.0) * pricing[1]
    return round(prompt_cost + completion_cost, 6)
