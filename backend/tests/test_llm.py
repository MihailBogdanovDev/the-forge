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

from forge.llm import AnthropicLLM


class _FakeMessages:
    def __init__(self, responses):
        self.responses, self.calls = list(responses), []

    async def parse(self, **kw):
        self.calls.append(kw)
        return self.responses.pop(0)

    create = parse


def _fake(responses):
    msgs = _FakeMessages(responses)
    return AnthropicLLM(client=NS(beta=NS(messages=msgs))), msgs


async def test_anthropic_structured_ok_and_params():
    brief = Brief(title="t", goal="g")
    llm, msgs = _fake([NS(stop_reason="end_turn", stop_details=None, parsed_output=brief)])
    out = await llm.structured(stage="intake", system="s", prompt="p", schema=Brief, effort="high")
    assert out is brief
    kw = msgs.calls[0]
    assert kw["output_format"] is Brief and kw["output_config"] == {"effort": "high"}
    assert kw["model"] == "claude-opus-5-5" and kw["fallbacks"] == "default"
    assert not {"temperature", "top_p", "top_k", "thinking", "tool_choice"} & set(kw)


async def test_anthropic_refusal_raises_stage_error():
    llm, _ = _fake([NS(stop_reason="refusal", stop_details=NS(category=None), parsed_output=None)])
    with pytest.raises(StageError, match="declined"):
        await llm.structured(stage="design", system="", prompt="", schema=Brief)


async def test_anthropic_research_pause_turn_loop():
    block = lambda t: NS(type="text", text=t)
    llm, msgs = _fake([
        NS(stop_reason="pause_turn", stop_details=None, content=[block("one")]),
        NS(stop_reason="end_turn", stop_details=None, content=[block("two")]),
    ])
    text = await llm.research(stage="research", system="", prompt="p", max_searches=3, allowed_domains=["a.com"])
    assert text == "one\ntwo"
    tool = msgs.calls[0]["tools"][0]
    assert tool == {"type": "web_search_20260209", "name": "web_search", "max_uses": 3, "allowed_domains": ["a.com"]}
    assert msgs.calls[1]["messages"][-1]["role"] == "assistant"
