import pytest

from forge.models import Usage
from forge.pricing import cost_usd


def test_cache_rates_opus():
    u = Usage(cache_creation_input_tokens=1_000_000, cache_read_input_tokens=1_000_000)
    assert cost_usd("claude-opus-5-5", u) == pytest.approx(5.0 + 0.20)


def test_cache_rates_sonnet_haiku():
    u = Usage(input_tokens=1_000_000, cache_creation_input_tokens=1_000_000, cache_read_input_tokens=1_000_000)
    assert cost_usd("claude-sonnet-5-5", u) == pytest.approx(2.0 + 2.5 + 0.10)
    assert cost_usd("claude-haiku-5-5", u) == pytest.approx(0.10 + 0.125 + 0.01)


def test_unknown_model_none():
    assert cost_usd("claude-nope", Usage(cache_read_input_tokens=5)) is None


def test_old_usage_json_loads_and_add():
    u = Usage.model_validate({"input_tokens": 5, "output_tokens": 1})
    assert u.cache_read_input_tokens == 0 and u.cache_creation_input_tokens == 0
    u.add(Usage(cache_read_input_tokens=7, cache_creation_input_tokens=3))
    assert (u.cache_read_input_tokens, u.cache_creation_input_tokens) == (7, 3)
