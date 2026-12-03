"""LLM layer: Protocol, demo-mode MockLLM and the real AnthropicLLM."""
from __future__ import annotations

import asyncio
import json
import os
import random
from pathlib import Path
from typing import Protocol, TypeVar

from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)

DEFAULT_MODEL = "claude-opus-5-5"
FIXTURE_DIR = Path(__file__).resolve().parent / "fixtures" / "plant_waterer"


class StageError(Exception):
    """A stage failed (API error, refusal, bad output)."""


class StageSkipped(Exception):
    """A stage cannot run (e.g. the CAD extra is not installed)."""


class LLM(Protocol):
    async def structured(
        self, *, stage: str, system: str, prompt: str, schema: type[T], effort: str = "medium"
    ) -> T: ...

    async def research(
        self, *, stage: str, system: str, prompt: str, max_searches: int = 6,
        allowed_domains: list[str] | None = None,
    ) -> str: ...


def model_for(stage: str) -> str:
    return os.environ.get(f"FORGE_MODEL_{stage.upper()}") or DEFAULT_MODEL


def is_mock_mode() -> bool:
    if os.environ.get("FORGE_MOCK", "").strip() not in ("", "0"):
        return True
    return not (os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN"))


def _delay_scale() -> float:
    try:
        return float(os.environ.get("FORGE_MOCK_DELAY", "1.0"))
    except ValueError:
        return 1.0


class MockLLM:
    """Serves canned plant-waterer stage outputs from fixtures."""

    async def structured(
        self, *, stage: str, system: str, prompt: str, schema: type[T], effort: str = "medium"
    ) -> T:
        path = FIXTURE_DIR / f"{stage}.json"
        if not path.is_file():
            raise StageError(f"No demo fixture for stage '{stage}'")
        scale = _delay_scale()
        if scale > 0:
            await asyncio.sleep(random.uniform(0.6, 1.5) * scale)
        return schema.model_validate(json.loads(path.read_text(encoding="utf-8")))

    async def research(
        self, *, stage: str, system: str, prompt: str, max_searches: int = 6,
        allowed_domains: list[str] | None = None,
    ) -> str:
        scale = _delay_scale()
        if scale > 0:
            await asyncio.sleep(random.uniform(0.3, 0.8) * scale)
        return f"[demo mode] research notes for {stage}"


# Server-side refusal fallback (beta). Verified present in anthropic SDK >= 2.16:
# client.beta.messages.parse/create accept `betas=` and `fallbacks=`.
_FALLBACK_KWARGS = {"betas": ["server-side-fallback-2026-07-01"], "fallbacks": "default"}
_WEB_SEARCH_TOOL = "web_search_20260209"
_MAX_PAUSE_CONTINUES = 5


class AnthropicLLM:
    def __init__(self, client=None):
        import anthropic

        self._anthropic = anthropic
        self.client = client or anthropic.AsyncAnthropic()

    # -- helpers ------------------------------------------------------------
    @staticmethod
    def _check_refusal(resp) -> None:
        if getattr(resp, "stop_reason", None) == "refusal":
            details = getattr(resp, "stop_details", None)
            category = getattr(details, "category", None) or "unspecified"
            raise StageError(f"Claude declined this step ({category})")

    async def structured(
        self, *, stage: str, system: str, prompt: str, schema: type[T], effort: str = "medium"
    ) -> T:
        try:
            resp = await self.client.beta.messages.parse(
                model=model_for(stage),
                max_tokens=16000,
                output_config={"effort": effort},
                system=system,
                messages=[{"role": "user", "content": prompt}],
                output_format=schema,
                **_FALLBACK_KWARGS,
            )
        except self._anthropic.APIError as exc:
            raise StageError(f"Anthropic API error: {exc}") from exc
        self._check_refusal(resp)
        if resp.parsed_output is None:
            raise StageError(f"Claude returned no structured output (stop_reason={resp.stop_reason})")
        return resp.parsed_output

    async def research(
        self, *, stage: str, system: str, prompt: str, max_searches: int = 6,
        allowed_domains: list[str] | None = None,
    ) -> str:
        tool: dict = {"type": _WEB_SEARCH_TOOL, "name": "web_search", "max_uses": max_searches}
        if allowed_domains:
            tool["allowed_domains"] = allowed_domains
        messages: list[dict] = [{"role": "user", "content": prompt}]
        texts: list[str] = []
        try:
            for _ in range(_MAX_PAUSE_CONTINUES + 1):
                resp = await self.client.beta.messages.create(
                    model=model_for(stage),
                    max_tokens=16000,
                    output_config={"effort": "medium"},
                    system=system,
                    messages=messages,
                    tools=[tool],
                    **_FALLBACK_KWARGS,
                )
                self._check_refusal(resp)
                texts.extend(b.text for b in resp.content if getattr(b, "type", None) == "text")
                if resp.stop_reason != "pause_turn":
                    break
                messages.append({"role": "assistant", "content": resp.content})
        except self._anthropic.APIError as exc:
            raise StageError(f"Anthropic API error: {exc}") from exc
        return "\n".join(t for t in texts if t).strip()


def get_llm() -> LLM:
    return MockLLM() if is_mock_mode() else AnthropicLLM()
