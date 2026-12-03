"""List prices (USD per million tokens, in/out) and cost estimates."""
from __future__ import annotations

from .models import Usage

PRICES: dict[str, tuple[float, float]] = {
    "claude-opus-5-5": (4.0, 20.0),
    "claude-sonnet-5-5": (2.0, 10.0),
    "claude-haiku-5-5": (0.10, 0.50),
    "claude-opus-5": (5.0, 25.0),
    "claude-fable-5-2": (8.0, 40.0),
}
WEB_SEARCH_USD = 0.01


def cost_usd(model: str, usage: Usage) -> float | None:
    """Estimated cost, or None when the model's price is unknown."""
    price = PRICES.get(model)
    if price is None:
        return None
    p_in, p_out = price
    total = usage.input_tokens / 1e6 * p_in + usage.output_tokens / 1e6 * p_out
    return round(total + usage.web_searches * WEB_SEARCH_USD, 6)
