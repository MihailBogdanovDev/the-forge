import os

import pytest
from pydantic import BaseModel

from forge.llm import MockLLM, StageError, get_llm, is_mock_mode, model_for
from forge.models import Brief


@pytest.fixture(autouse=True)
def _nodelay(monkeypatch):
    monkeypatch.setenv("FORGE_MOCK_DELAY", "0")


async def test_mock_structured_returns_model():
    b = await MockLLM().structured(stage="intake", system="", prompt="", schema=Brief)
    assert isinstance(b, Brief) and b.title


async def test_mock_research_returns_notes():
    assert "demo mode" in await MockLLM().research(stage="research", system="", prompt="")


async def test_mock_unknown_stage_raises():
    class X(BaseModel):
        a: int = 1

    with pytest.raises(StageError):
        await MockLLM().structured(stage="nonsense", system="", prompt="", schema=X)


def test_is_mock_mode_without_key(monkeypatch):
    monkeypatch.delenv("FORGE_MOCK", raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_AUTH_TOKEN", raising=False)
    assert is_mock_mode() is True
    assert isinstance(get_llm(), MockLLM)


def test_is_mock_mode_with_key(monkeypatch):
    monkeypatch.delenv("FORGE_MOCK", raising=False)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test")
    assert is_mock_mode() is False
    monkeypatch.setenv("FORGE_MOCK", "1")
    assert is_mock_mode() is True


def test_model_for_env_override(monkeypatch):
    monkeypatch.delenv("FORGE_MODEL_DESIGN", raising=False)
    assert model_for("design") == "claude-opus-5-5"
    monkeypatch.setenv("FORGE_MODEL_DESIGN", "claude-sonnet-5-5")
    assert model_for("design") == "claude-sonnet-5-5"


# ---- AnthropicLLM against a fake client (no network) ------------------------
from types import SimpleNamespace as NS

from forge import logbus
from forge.llm import STAGE_MAX_TOKENS, AnthropicLLM
from forge.logbus import ProjectLog, read_log, use_project_log, use_stage
from forge.pricing import cost_usd
from forge.models import Usage
from forge.store import Store


class _FakeStream:
    def __init__(self, final=None, events=(), raises=None):
        self.final, self.events, self.raises = final, list(events), raises

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    def __aiter__(self):
        async def gen():
            for e in self.events:
                yield e
        return gen()

    async def get_final_message(self):
        if self.raises is not None:
            raise self.raises
        return self.final


class _FakeMessages:
    def __init__(self, streams):
        self.streams, self.calls = list(streams), []

    def stream(self, **kw):
        self.calls.append(kw)
        return self.streams.pop(0)


def _fake(streams):
    msgs = _FakeMessages(streams)
    return AnthropicLLM(client=NS(beta=NS(messages=msgs))), msgs


def _usage(inp=10, out=20, thinking=None, searches=None):
    return NS(
        input_tokens=inp, output_tokens=out,
        output_tokens_details=NS(thinking_tokens=thinking) if thinking is not None else None,
        server_tool_use=NS(web_search_requests=searches) if searches is not None else None,
    )


def _msg(parsed=None, stop="end_turn", usage=None, content=()):
    return NS(stop_reason=stop, stop_details=None, parsed_output=parsed, usage=usage or _usage(),
              content=list(content))


def _truncated():
    try:
        Brief.model_validate_json('{"title": "x')
    except ValueError as exc:  # pydantic.ValidationError
        return exc
    raise AssertionError


@pytest.fixture
def run_log(tmp_path):
    store = Store(tmp_path)
    plog = ProjectLog(store, "p1")
    with use_project_log(plog):
        yield store


async def test_anthropic_structured_ok_and_params(run_log):
    brief = Brief(title="t", goal="g")
    llm, msgs = _fake([_FakeStream(_msg(brief))])
    out = await llm.structured(stage="intake", system="s", prompt="p", schema=Brief, effort="high")
    assert out is brief
    kw = msgs.calls[0]
    assert kw["output_format"] is Brief and kw["output_config"] == {"effort": "high"}
    assert kw["model"] == "claude-sonnet-5-5" and kw["fallbacks"] == "default"
    assert kw["max_tokens"] == 24000
    assert not {"temperature", "top_p", "top_k", "thinking", "tool_choice"} & set(kw)


async def test_anthropic_refusal_raises_stage_error():
    llm, _ = _fake([_FakeStream(_msg(None, stop="refusal"))])
    with pytest.raises(StageError, match="declined"):
        await llm.structured(stage="design", system="", prompt="", schema=Brief)


async def test_anthropic_research_pause_turn_loop():
    block = lambda t: NS(type="text", text=t)
    llm, msgs = _fake([
        _FakeStream(_msg(stop="pause_turn", content=[block("one")])),
        _FakeStream(_msg(stop="end_turn", content=[block("two")])),
    ])
    text = await llm.research(stage="research", system="", prompt="p", max_searches=3, allowed_domains=["a.com"])
    assert text == "one\ntwo"
    tool = msgs.calls[0]["tools"][0]
    assert tool == {"type": "web_search_20260209", "name": "web_search", "max_uses": 3, "allowed_domains": ["a.com"]}
    assert msgs.calls[1]["messages"][-1]["role"] == "assistant"
    assert msgs.calls[0]["max_tokens"] == 24000


def test_stage_caps():
    assert STAGE_MAX_TOKENS["design"] == 48000 and STAGE_MAX_TOKENS["guide"] == 48000
    assert STAGE_MAX_TOKENS["intake"] == 24000


async def test_structured_truncation_retries_with_double_cap(run_log):
    brief = Brief(title="t", goal="g")
    llm, msgs = _fake([_FakeStream(raises=_truncated()), _FakeStream(_msg(brief))])
    with use_stage("design"):
        out = await llm.structured(stage="design", system="", prompt="", schema=Brief)
    assert out is brief
    assert [c["max_tokens"] for c in msgs.calls] == [48000, 96000]
    assert any(e.level == "warn" for e in read_log(run_log, "p1"))


async def test_structured_stop_reason_max_tokens_retries(run_log):
    brief = Brief(title="t", goal="g")
    llm, msgs = _fake([_FakeStream(_msg(None, stop="max_tokens")), _FakeStream(_msg(brief))])
    assert await llm.structured(stage="intake", system="", prompt="", schema=Brief) is brief
    assert [c["max_tokens"] for c in msgs.calls] == [24000, 48000]


async def test_structured_truncation_twice_raises_stage_error(run_log):
    llm, msgs = _fake([_FakeStream(raises=_truncated()), _FakeStream(raises=_truncated())])
    with pytest.raises(StageError) as ei:
        await llm.structured(stage="design", system="", prompt="", schema=Brief)
    text = str(ei.value)
    assert "ran out of output room" in text and "pydantic" not in text.lower()
    assert len(msgs.calls) == 2


async def test_api_error_becomes_stage_error(run_log):
    import anthropic, httpx

    req = httpx.Request("POST", "http://x")
    exc = anthropic.APIConnectionError(request=req)
    llm, _ = _fake([_FakeStream(raises=exc)])
    with pytest.raises(StageError, match="Anthropic API error"):
        await llm.structured(stage="intake", system="", prompt="", schema=Brief)


async def test_usage_and_cost(run_log):
    brief = Brief(title="t", goal="g")
    llm, _ = _fake([_FakeStream(_msg(brief, usage=_usage(1000, 2000, thinking=700, searches=2)))])
    with use_stage("design") as acc:
        await llm.structured(stage="design", system="", prompt="", schema=Brief)
    assert (acc.input_tokens, acc.output_tokens, acc.thinking_tokens, acc.web_searches) == (1000, 2000, 700, 2)
    assert acc.cost_usd == pytest.approx(1000 / 1e6 * 4 + 2000 / 1e6 * 20 + 0.02)
    done = [e for e in read_log(run_log, "p1") if e.data.get("output_tokens")]
    assert done and done[0].data["thinking_tokens"] == 700 and done[0].data["web_searches"] == 2


async def test_usage_none_fields(run_log):
    llm, _ = _fake([_FakeStream(_msg(Brief(title="t", goal="g"), usage=_usage(5, 6)))])
    with use_stage("intake") as acc:
        await llm.structured(stage="intake", system="", prompt="", schema=Brief)
    assert acc.thinking_tokens == 0 and acc.web_searches == 0


async def test_research_logs_search_queries(run_log):
    block = NS(type="server_tool_use", name="web_search", input={"query": "IRLZ44N price"})
    events = [NS(type="content_block_stop", content_block=block)]
    llm, _ = _fake([_FakeStream(_msg(content=[NS(type="text", text="x")]), events=events)])
    with use_stage("source_parts"):
        await llm.research(stage="source_parts", system="", prompt="p")
    assert any("IRLZ44N price" in e.msg for e in read_log(run_log, "p1"))


def test_cost_usd():
    u = Usage(input_tokens=1_000_000, output_tokens=1_000_000, web_searches=2)
    assert cost_usd("claude-opus-5-5", u) == 24.02
    assert cost_usd("claude-haiku-5-5", Usage(input_tokens=1_000_000)) == 0.10
    assert cost_usd("claude-unknown-9", u) is None


async def test_mock_logs_fixture(run_log):
    with use_stage("intake"):
        await MockLLM().structured(stage="intake", system="", prompt="", schema=Brief)
    assert any("mock" in e.msg and "intake.json" in e.msg for e in read_log(run_log, "p1"))


async def test_truncated_attempt_is_still_billed(run_log):
    brief = Brief(title="t", goal="g")
    llm, _ = _fake([_FakeStream(raises=_truncated()), _FakeStream(_msg(brief, usage=_usage(100, 200)))])
    with use_stage("design") as acc:
        await llm.structured(stage="design", system="", prompt="", schema=Brief)
    # failed attempt estimated at the full 48k cap, plus the successful attempt's 200
    assert acc.output_tokens == 48000 + 200
    assert acc.cost_usd > 0.96


# ---- model routing ----------------------------------------------------------
from forge.llm import OPUS, SONNET


@pytest.fixture
def clean_model_env(monkeypatch):
    for k in list(os.environ):
        if k.startswith("FORGE_MODEL_"):
            monkeypatch.delenv(k)


def test_default_routing(clean_model_env):
    for s in ("research", "design", "assess"):
        assert model_for(s) == OPUS
    for s in ("intake", "source_parts", "learn", "scene", "cad", "guide"):
        assert model_for(s) == SONNET
    assert model_for("research", "extract") == SONNET


def test_env_override_precedence(clean_model_env, monkeypatch):
    monkeypatch.setenv("FORGE_MODEL_SCENE", OPUS)
    assert model_for("scene") == OPUS
    monkeypatch.setenv("FORGE_MODEL_RESEARCH", "m-stage")
    assert model_for("research", "extract") == "m-stage"
    assert model_for("research") == "m-stage"
    monkeypatch.setenv("FORGE_MODEL_RESEARCH_EXTRACT", "m-step")
    assert model_for("research", "extract") == "m-step"
    assert model_for("research") == "m-stage"


async def test_structured_uses_step_model(clean_model_env, run_log):
    brief = Brief(title="t", goal="g")
    llm, msgs = _fake([_FakeStream(_msg(brief))])
    await llm.structured(stage="research", step="extract", system="s", prompt="p", schema=Brief)
    assert msgs.calls[0]["model"] == SONNET


async def test_mock_accepts_step():
    b = await MockLLM().structured(stage="intake", step="x", system="", prompt="", schema=Brief)
    assert b.title


# ---- model routing for search vs extract ------------------------------------
def test_search_extract_routing(monkeypatch):
    for k in list(os.environ):
        if k.startswith("FORGE_MODEL_"):
            monkeypatch.delenv(k)
    for stage in ("source_parts", "learn", "research"):
        assert model_for(stage, "search") == "claude-opus-5-5"
        assert model_for(stage, "extract") == "claude-sonnet-5-5"
    monkeypatch.setenv("FORGE_MODEL_SOURCE_PARTS_SEARCH", "claude-sonnet-5-5")
    assert model_for("source_parts", "search") == "claude-sonnet-5-5"


async def test_research_uses_search_step_model(monkeypatch):
    for k in list(os.environ):
        if k.startswith("FORGE_MODEL_"):
            monkeypatch.delenv(k)
    llm, msgs = _fake([_FakeStream(_msg(content=[NS(type="text", text="x")])),
                       _FakeStream(_msg(content=[NS(type="text", text="y")]))])
    await llm.research(stage="source_parts", system="", prompt="p")
    monkeypatch.setenv("FORGE_MODEL_LEARN_SEARCH", "claude-sonnet-5-5")
    await llm.research(stage="learn", system="", prompt="p")
    assert [c["model"] for c in msgs.calls] == ["claude-opus-5-5", "claude-sonnet-5-5"]


def _bad_request(message):
    import anthropic
    import httpx

    req = httpx.Request("POST", "https://api.anthropic.com/v1/messages")
    resp = httpx.Response(400, request=req, json={"error": {"message": message}})
    return anthropic.BadRequestError(message, response=resp, body={"error": {"message": message}})


async def test_grammar_too_large_gives_clear_error():
    llm, _ = _fake([_FakeStream(raises=_bad_request("The compiled grammar is too large"))])
    with pytest.raises(StageError, match=r"grammar too large.*forge-check-schemas.*Brief"):
        await llm.structured(stage="intake", system="", prompt="", schema=Brief)


async def test_other_bad_request_stays_generic():
    llm, _ = _fake([_FakeStream(raises=_bad_request("nope"))])
    with pytest.raises(StageError, match="Anthropic API error"):
        await llm.structured(stage="intake", system="", prompt="", schema=Brief)


async def test_research_caching_and_cache_meters(run_log):
    u = _usage(16, 100, searches=3)
    u.cache_creation_input_tokens, u.cache_read_input_tokens = 10_000, 45_000
    llm, msgs = _fake([_FakeStream(_msg(content=[NS(type="text", text="x")], usage=u))])
    with use_stage("source_parts") as acc:
        await llm.research(stage="source_parts", system="", prompt="p")
    assert msgs.calls[0]["cache_control"] == {"type": "ephemeral"}
    assert (acc.cache_creation_input_tokens, acc.cache_read_input_tokens) == (10_000, 45_000)
    assert acc.cost_usd == pytest.approx(16 / 1e6 * 4 + 100 / 1e6 * 20 + 0.01 * 3 + 10_000 / 1e6 * 5 + 45_000 / 1e6 * 0.2)
    assert any("cache 45k read / 10k write" in e.msg for e in read_log(run_log, "p1"))


async def test_structured_has_no_cache_control():
    llm, msgs = _fake([_FakeStream(_msg(Brief(title="t", goal="g")))])
    await llm.structured(stage="intake", system="", prompt="", schema=Brief)
    assert "cache_control" not in msgs.calls[0]
