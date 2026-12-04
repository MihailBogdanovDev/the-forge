"""Live probe: does prompt caching work inside the server-side web-search loop?

Usage: uv run --extra cad python scripts/probe_cache.py [top|system]
Makes ONE real call (~$0.2). Never prints the API key.
"""
from __future__ import annotations

import asyncio
import sys
import time

from forge.env import load_env

load_env()

from forge.llm import _FALLBACK_KWARGS, _WEB_SEARCH_TOOL, OPUS, AnthropicLLM  # noqa: E402

SYSTEM = "You are a careful electronics purchasing researcher. Cite the shop and price you find."
PROMPT = "Find the price of a BH1750 GY-302 module at a European shop."


async def main(form: str) -> None:
    llm = AnthropicLLM()
    kw: dict = {}
    system: object = SYSTEM
    if form == "top":
        kw["cache_control"] = {"type": "ephemeral"}
    else:
        system = [{"type": "text", "text": SYSTEM, "cache_control": {"type": "ephemeral"}}]
    tool = {"type": _WEB_SEARCH_TOOL, "name": "web_search", "max_uses": 3}
    started = time.monotonic()
    resp = await llm._stream(
        "probe", OPUS, max_tokens=8000, output_config={"effort": "medium"}, system=system,
        messages=[{"role": "user", "content": PROMPT}], tools=[tool], **kw, **_FALLBACK_KWARGS,
    )
    u = llm._usage_of(resp, OPUS)
    print(f"form={form} stop={resp.stop_reason} {time.monotonic() - started:.0f}s")
    print(f"input={u.input_tokens} output={u.output_tokens} cache_write={u.cache_creation_input_tokens} "
          f"cache_read={u.cache_read_input_tokens} searches={u.web_searches} cost=${u.cost_usd:.4f}")
    its = getattr(resp.usage, "iterations", None)
    if its:
        for i in its:
            print("  iter", getattr(i, "type", "?"), getattr(i, "input_tokens", None),
                  getattr(i, "cache_creation_input_tokens", None), getattr(i, "cache_read_input_tokens", None))


asyncio.run(main(sys.argv[1] if len(sys.argv) > 1 else "top"))
