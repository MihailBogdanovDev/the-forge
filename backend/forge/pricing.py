"""List prices (USD per million tokens) and cost estimates."""
from __future__ import annotations

from .models import Usage

# model -> (input, output, cache write 5-min, cache read)
_PRICES: dict[str, tuple[float, float, float, float]] = {
    "claude-opus-5-5": (4.0, 20.0, 5.0, 0.20),
    "claude-sonnet-5-5": (2.0, 10.0, 2.5, 0.10),
    "claude-haiku-5-5": (0.10, 0.50, 0.125, 0.01),
    "claude-opus-5": (5.0, 25.0, 6.25, 0.50),
    "claude-fable-5-2": (8.0, 40.0, 10.0, 0.20),
}
# Back-compat view: (input, output) only.
PRICES: dict[str, tuple[float, float]] = {m: (p[0], p[1]) for m, p in _PRICES.items()}
WEB_SEARCH_USD = 0.01


def cost_usd(model: str, usage: Usage) -> float | None:
    """Estimated cost, or None when the model's price is unknown.

    input_tokens is the uncached remainder; cache writes/reads are billed separately.
    """
    price = _PRICES.get(model)
    if price is None:
        return None
    p_in, p_out, p_write, p_read = price
    total = (
        usage.input_tokens / 1e6 * p_in + usage.output_tokens / 1e6 * p_out
        + usage.cache_creation_input_tokens / 1e6 * p_write
        + usage.cache_read_input_tokens / 1e6 * p_read
    )
    return round(total + usage.web_searches * WEB_SEARCH_USD, 6)
