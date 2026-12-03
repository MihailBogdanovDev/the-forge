from types import SimpleNamespace as NS

import pytest

from forge import check_schemas as cs
from tests.test_llm import _bad_request


class _Stream:
    def __init__(self, behavior):
        self.behavior = behavior

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    def __aiter__(self):
        async def gen():
            if False:
                yield
        return gen()

    async def get_final_message(self):
        if isinstance(self.behavior, Exception):
            raise self.behavior
        return NS(stop_reason="max_tokens", usage=NS(input_tokens=100, output_tokens=64))


def _client(behavior_by_schema, calls):
    def stream(**kw):
        calls.append(kw)
        return _Stream(behavior_by_schema(kw["output_format"].__name__))
    return NS(beta=NS(messages=NS(stream=stream)))


@pytest.fixture
def real_mode(monkeypatch):
    monkeypatch.delenv("FORGE_MOCK", raising=False)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test")


def test_pass_on_max_tokens_and_value_error(monkeypatch, real_mode, capsys):
    calls = []
    behave = lambda name: ValueError("trunc") if name == "Scene" else "ok"
    monkeypatch.setattr(cs, "make_client", lambda: _client(behave, calls))
    assert cs.main([]) == 0
    out = capsys.readouterr().out
    assert out.count("PASS") == len(cs.CHECKS) and "FAIL" not in out and "estimated cost" in out
    assert all(c["max_tokens"] == 64 and c["fallbacks"] == "default" for c in calls)


def test_fail_on_bad_request_exit_1(monkeypatch, real_mode, capsys):
    behave = lambda name: _bad_request("grammar is too large") if name == "Design" else "ok"
    monkeypatch.setattr(cs, "make_client", lambda: _client(behave, []))
    assert cs.main([]) == 1
    out = capsys.readouterr().out
    assert "FAIL" in out and "grammar is too large" in out


def test_stages_option_limits(monkeypatch, real_mode):
    calls = []
    monkeypatch.setattr(cs, "make_client", lambda: _client(lambda n: "ok", calls))
    assert cs.main(["--stages", "scene,design"]) == 0
    assert [c["output_format"].__name__ for c in calls] == ["Design", "Scene"]
    assert cs.main(["--stages", "bogus"]) == 2


def test_refuses_mock_mode(monkeypatch, capsys):
    monkeypatch.setenv("FORGE_MOCK", "1")
    monkeypatch.setattr(cs, "make_client", lambda: pytest.fail("must not create client"))
    assert cs.main([]) == 2
    assert "Mock mode" in capsys.readouterr().out
