"""LLM layer: Protocol, demo-mode MockLLM and the real AnthropicLLM."""
from __future__ import annotations

import asyncio
import json
import os
import random
import time
from pathlib import Path
from typing import Protocol, TypeVar

from pydantic import BaseModel

from . import logbus
from .models import Usage
from .pricing import cost_usd

T = TypeVar("T", bound=BaseModel)

OPUS = "claude-opus-5-5"
SONNET = "claude-sonnet-5-5"
# Opus only for research/reasoning stages; everything else (extraction, coding, writing) runs on Sonnet.
STAGE_MODELS: dict[str, str] = {
    "research": OPUS, "design": OPUS, "assess": OPUS, "research.extract": SONNET,
    # Web-search calls need the stronger model; their extraction steps stay on Sonnet (the default).
    "source_parts.search": OPUS, "learn.search": OPUS,
}
DEFAULT_MODEL = SONNET
MODEL_MAX_TOKENS = 128_000
# max_tokens per stage; adaptive thinking shares this budget with the visible output.
STAGE_MAX_TOKENS: dict[str, int] = {
    "design": 48_000, "guide": 48_000,
    "assess": 32_000, "scene": 32_000, "cad": 32_000, "source_parts": 32_000, "learn": 32_000,
    "intake": 24_000, "research": 24_000,
}
DEFAULT_MAX_TOKENS = 32_000
FIXTURE_DIR = Path(__file__).resolve().parent / "fixtures" / "plant_waterer"


class StageError(Exception):
    """A stage failed (API error, refusal, bad output)."""


class FatalApiError(StageError):
    """An account-level API error (no credits, bad key, no access): every further call would fail too."""


MSG_NO_CREDITS = (
    "Out of Anthropic API credits. Add credits at console.anthropic.com (Plans & Billing), then press RETRY."
)
MSG_BAD_KEY = "Anthropic API key rejected (check ANTHROPIC_API_KEY in backend/.env)."
MSG_DENIED = "Anthropic API access denied for this key/model."


def _classify_api_error(exc: Exception) -> StageError:
    """Log the raw API error and turn it into a StageError (FatalApiError when retrying cannot help)."""
    import anthropic  # noqa: PLC0415

    logbus.log("error", f"Anthropic API error: {exc}")
    status = getattr(exc, "status_code", None)
    if "credit balance" in str(exc).lower():
        return FatalApiError(MSG_NO_CREDITS)
    if isinstance(exc, anthropic.AuthenticationError) or status == 401:
        return FatalApiError(MSG_BAD_KEY)
    if isinstance(exc, anthropic.PermissionDeniedError) or status == 403:
        return FatalApiError(MSG_DENIED)
    return StageError(f"Anthropic API error: {exc}")


class StageSkipped(Exception):
    """A stage cannot run (e.g. the CAD extra is not installed)."""


class LLM(Protocol):
    async def structured(
        self, *, stage: str, system: str, prompt: str, schema: type[T], effort: str = "medium",
        step: str = "",
    ) -> T: ...

    async def research(
        self, *, stage: str, system: str, prompt: str, max_searches: int = 6,
        allowed_domains: list[str] | None = None,
    ) -> str: ...


def model_for(stage: str, step: str = "") -> str:
    """Env FORGE_MODEL_{STAGE}_{STEP} > FORGE_MODEL_{STAGE} > table[stage.step] > table[stage] > default."""
    if step and (m := os.environ.get(f"FORGE_MODEL_{stage.upper()}_{step.upper()}")):
        return m
    if m := os.environ.get(f"FORGE_MODEL_{stage.upper()}"):
        return m
    if step and f"{stage}.{step}" in STAGE_MODELS:
        return STAGE_MODELS[f"{stage}.{step}"]
    return STAGE_MODELS.get(stage, DEFAULT_MODEL)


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
        self, *, stage: str, system: str, prompt: str, schema: type[T], effort: str = "medium",
        step: str = "",
    ) -> T:
        path = FIXTURE_DIR / f"{stage}.json"
        if not path.is_file():
            raise StageError(f"No demo fixture for stage '{stage}'")
        logbus.log("info", f"mock · fixture {stage}.json")
        scale = _delay_scale()
        if scale > 0:
            await asyncio.sleep(random.uniform(0.6, 1.5) * scale)
        return schema.model_validate(json.loads(path.read_text(encoding="utf-8")))

    async def research(
        self, *, stage: str, system: str, prompt: str, max_searches: int = 6,
        allowed_domains: list[str] | None = None,
    ) -> str:
        logbus.log("info", f"mock · research notes for {stage} (no web search)")
        scale = _delay_scale()
        if scale > 0:
            await asyncio.sleep(random.uniform(0.3, 0.8) * scale)
        return f"[demo mode] research notes for {stage}"


# Server-side refusal fallback (beta). Verified present in anthropic SDK >= 2.16:
# client.beta.messages.stream/create accept `betas=` and `fallbacks=`.
_FALLBACK_KWARGS = {"betas": ["server-side-fallback-2026-07-01"], "fallbacks": "default"}
# Top-level automatic caching (5-min TTL). Verified live: inside the server-side web-search loop every
# iteration after the first reads the earlier iterations' prefix from cache. Used only for research():
# a single-shot structured() call would just pay the write surcharge with nothing to read back.
_CACHE_KWARGS = {"cache_control": {"type": "ephemeral"}}
_WEB_SEARCH_TOOL ="web_search_20260209"
_MAX_PAUSE_CONTINUES = 5
_PROGRESS_EVERY_S = 10.0


def _stage_cap(stage: str) -> int:
    return STAGE_MAX_TOKENS.get(stage, DEFAULT_MAX_TOKENS)


def _k(n: int) -> str:
    return f"{n // 1000}k"


class AnthropicLLM:
    def __init__(self, client=None):
        import anthropic

        self._anthropic = anthropic
        self.client = client or anthropic.AsyncAnthropic(max_retries=4)

    # -- helpers ------------------------------------------------------------
    @staticmethod
    def _check_refusal(resp) -> None:
        if getattr(resp, "stop_reason", None) == "refusal":
            details = getattr(resp, "stop_details", None)
            category = getattr(details, "category", None) or "unspecified"
            raise StageError(f"Claude declined this step ({category})")

    @staticmethod
    def _usage_of(resp, model: str) -> Usage:
        u = getattr(resp, "usage", None)
        details = getattr(u, "output_tokens_details", None)
        tool = getattr(u, "server_tool_use", None)
        usage = Usage(
            input_tokens=getattr(u, "input_tokens", 0) or 0,
            output_tokens=getattr(u, "output_tokens", 0) or 0,
            thinking_tokens=getattr(details, "thinking_tokens", 0) or 0,
            web_searches=getattr(tool, "web_search_requests", 0) or 0,
            # Top-level usage totals already cover all server-side loop iterations (per the SDK docs
            # for `iterations`), so these are not summed again.
            cache_creation_input_tokens=getattr(u, "cache_creation_input_tokens", 0) or 0,
            cache_read_input_tokens=getattr(u, "cache_read_input_tokens", 0) or 0,
        )
        cost = cost_usd(model, usage)
        if cost is None:
            logbus.log("warn", f"price unknown for model {model}; cost counted as 0")
        usage.cost_usd = cost or 0.0
        return usage

    async def _stream(self, label: str, model: str, **kwargs):
        """Stream one request, logging progress and web searches. Returns the final message."""
        started = last = time.monotonic()
        async with self.client.beta.messages.stream(model=model, **kwargs) as stream:
            try:
                return await self._consume(stream, label, started, last)
            except ValueError:
                # Parse failed mid-stream (usually truncation at the cap). Those tokens were still billed:
                # record input from message_start and estimate output as the full cap.
                self._record_failed(stream, model, kwargs.get("max_tokens", 0), started)
                raise

    def _record_failed(self, stream, model: str, cap: int, started: float) -> None:
        snap = getattr(stream, "current_message_snapshot", None)
        u = getattr(snap, "usage", None)
        usage = Usage(input_tokens=getattr(u, "input_tokens", 0) or 0, output_tokens=cap)
        usage.cost_usd = cost_usd(model, usage) or 0.0
        logbus.add_usage(usage)
        logbus.log(
            "info", f"failed attempt billed (estimate) · {usage.input_tokens} in / ~{cap} out · "
            f"~${usage.cost_usd:.4f}",
            duration_s=round(time.monotonic() - started, 1), estimated=True, **usage.model_dump(),
        )

    async def _consume(self, stream, label: str, started: float, last: float):
        """Iterate stream events (progress + search logging) and return the final message."""
        text_chars = think_chars = 0
        async for ev in stream:
            kind = getattr(ev, "type", None)
            if kind == "content_block_delta":
                delta = ev.delta
                dtype = getattr(delta, "type", None)
                if dtype == "text_delta":
                    text_chars += len(delta.text)
                elif dtype == "thinking_delta":
                    think_chars += len(delta.thinking)
            elif kind == "content_block_stop":
                block = getattr(ev, "content_block", None)
                if getattr(block, "type", None) == "server_tool_use":
                    query = (getattr(block, "input", None) or {}).get("query")
                    if query:
                        logbus.log("info", f'search: "{query}"', query=query)
            now = time.monotonic()
            if now - last >= _PROGRESS_EVERY_S:
                last = now
                logbus.log(
                    "info", f"{label} · streaming {now - started:.0f}s · {text_chars} chars out, "
                    f"{think_chars} chars thinking",
                    elapsed_s=round(now - started, 1), chars=text_chars, thinking_chars=think_chars,
                )
        return await stream.get_final_message()

    def _record(self, resp, model: str, started: float) -> Usage:
        usage = self._usage_of(resp, model)
        logbus.add_usage(usage)
        cache = ""
        if usage.cache_read_input_tokens or usage.cache_creation_input_tokens:
            cache = (f" · cache {_k(usage.cache_read_input_tokens)} read / "
                     f"{_k(usage.cache_creation_input_tokens)} write")
        logbus.log(
            "info", f"done · {usage.input_tokens} in / {usage.output_tokens} out "
            f"({usage.thinking_tokens} thinking){cache} · ${usage.cost_usd:.4f}",
            duration_s=round(time.monotonic() - started, 1), **usage.model_dump(),
        )
        return usage

    async def structured(
        self, *, stage: str, system: str, prompt: str, schema: type[T], effort: str = "medium",
        step: str = "",
    ) -> T:
        model = model_for(stage, step)
        cap = first_cap = _stage_cap(stage)
        for attempt in (1, 2):
            label = f"{model} · effort {effort} · cap {_k(cap)}"
            logbus.log("info", f"→ {label}", model=model, effort=effort, cap=cap, attempt=attempt)
            started = time.monotonic()
            problem = ""
            try:
                resp = await self._stream(
                    label, model, max_tokens=cap, output_config={"effort": effort}, system=system,
                    messages=[{"role": "user", "content": prompt}], output_format=schema,
                    **_FALLBACK_KWARGS,
                )
            except self._anthropic.BadRequestError as exc:
                if "grammar is too large" in str(exc).lower():
                    msg = (
                        f"{stage}: the output format is too complex for structured output (grammar too large). "
                        "This is a bug in The Forge — run `uv run --extra cad forge-check-schemas` and "
                        f"simplify the {schema.__name__} schema."
                    )
                    logbus.log("error", msg)
                    raise StageError(msg) from exc
                raise _classify_api_error(exc) from exc
            except self._anthropic.APIError as exc:
                raise _classify_api_error(exc) from exc
            except ValueError as exc:  # pydantic.ValidationError too: truncated or invalid JSON
                problem = "output cut off or invalid"
                logbus.log("debug", f"parse failure: {str(exc)[:300]}")
            else:
                self._record(resp, model, started)
                self._check_refusal(resp)
                if resp.stop_reason == "max_tokens":
                    problem = "hit the token cap"
                elif resp.parsed_output is None:
                    problem = f"returned no structured output (stop_reason={resp.stop_reason})"
                else:
                    return resp.parsed_output
            if attempt == 1:
                new_cap = min(cap * 2, MODEL_MAX_TOKENS)
                logbus.log("warn", f"{problem}; retrying once with cap {_k(new_cap)}", cap=new_cap)
                if new_cap == cap:
                    break
                cap = new_cap
        raise StageError(
            f"{stage.capitalize()} ran out of output room twice ({_k(first_cap)}, then {_k(cap)} tokens). "
            "Try RETRY, or lower effort."
        ) if cap != first_cap else StageError(
            f"{stage.capitalize()} ran out of output room at {_k(cap)} tokens. Try RETRY, or lower effort."
        )

    async def research(
        self, *, stage: str, system: str, prompt: str, max_searches: int = 6,
        allowed_domains: list[str] | None = None,
    ) -> str:
        model = model_for(stage, "search")
        cap = _stage_cap(stage)
        tool: dict = {"type": _WEB_SEARCH_TOOL, "name": "web_search", "max_uses": max_searches}
        if allowed_domains:
            tool["allowed_domains"] = allowed_domains
        messages: list[dict] = [{"role": "user", "content": prompt}]
        texts: list[str] = []
        try:
            for turn in range(_MAX_PAUSE_CONTINUES + 1):
                label = f"{model} · effort medium · cap {_k(cap)} · web search"
                logbus.log("info", f"→ {label}" + (f" · continue {turn}" if turn else ""), model=model, cap=cap)
                started = time.monotonic()
                resp = await self._stream(
                    label, model, max_tokens=cap, output_config={"effort": "medium"}, system=system,
                    messages=messages, tools=[tool], **_CACHE_KWARGS, **_FALLBACK_KWARGS,
                )
                self._record(resp, model, started)
                self._check_refusal(resp)
                if resp.stop_reason == "max_tokens":
                    logbus.log("warn", "research notes hit the token cap; using what was written")
                texts.extend(b.text for b in resp.content if getattr(b, "type", None) == "text")
                if resp.stop_reason != "pause_turn":
                    break
                messages.append({"role": "assistant", "content": resp.content})
        except self._anthropic.APIError as exc:
            raise _classify_api_error(exc) from exc
        return "\n".join(t for t in texts if t).strip()


def get_llm() -> LLM:
    return MockLLM() if is_mock_mode() else AnthropicLLM()
