import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from forge.models import Bom, BomItem, Design, Inventory
from forge.nodes import source_parts
from forge.price_cache import FILE_NAME, PriceCache, part_key
from forge.store import Store

FIX = Path(__file__).resolve().parent.parent / "forge" / "fixtures" / "plant_waterer"


def _design():
    return Design.model_validate(json.loads((FIX / "design.json").read_text(encoding="utf-8")))


class FakeLLM:
    def __init__(self):
        self.research_prompts, self.structured_prompts = [], []

    async def research(self, *, prompt, **kw):
        self.research_prompts.append(prompt)
        return "notes"

    async def structured(self, *, prompt, schema, **kw):
        self.structured_prompts.append(prompt)
        ids = [c.id for c in _design().components if f'"id": "{c.id}"' in prompt]
        return Bom(items=[BomItem(component_id=i, name=i, unit_price=1.5, url=f"https://shop/{i}") for i in ids],
                   priced_on="2026-01-01")


class Ctx:
    def __init__(self, tmp_path, llm):
        self.llm, self.store, self.inventory = llm, Store(tmp_path), Inventory()


async def test_full_hit_skips_search(tmp_path):
    d = _design()
    cache = PriceCache(tmp_path)
    cache.put_items([(c, BomItem(component_id=c.id, name=c.name, unit_price=2.0, url="https://x")) for c in d.components])
    llm = FakeLLM()
    out = await source_parts.run({"design": d, "prompt": "p"}, Ctx(tmp_path, llm))
    assert llm.research_prompts == [] and llm.structured_prompts == []
    assert [i.component_id for i in out["bom"].items] == [c.id for c in d.components]
    assert out["bom"].items[0].unit_price == 2.0 and out["bom"].priced_on


async def test_partial_hit_searches_only_missing_and_caches(tmp_path):
    d = _design()
    first, rest = d.components[0], d.components[1:]
    PriceCache(tmp_path).put_items([(first, BomItem(component_id=first.id, name=first.name, unit_price=9.0))])
    llm = FakeLLM()
    out = await source_parts.run({"design": d, "prompt": "p"}, Ctx(tmp_path, llm))
    assert len(llm.research_prompts) == 1
    assert f'"id": "{first.id}"' not in llm.research_prompts[0]
    assert all(f'"id": "{c.id}"' in llm.research_prompts[0] for c in rest)
    assert [i.component_id for i in out["bom"].items] == [c.id for c in d.components]
    assert out["bom"].items[0].unit_price == 9.0 and out["bom"].items[1].unit_price == 1.5
    # new prices were written: a second run is a full hit
    llm2 = FakeLLM()
    await source_parts.run({"design": d, "prompt": "p"}, Ctx(tmp_path, llm2))
    assert llm2.research_prompts == []


def test_expiry(tmp_path):
    c = _design().components[0]
    old = datetime.now(timezone.utc) - timedelta(days=8)
    PriceCache(tmp_path, now=lambda: old).put_items([(c, BomItem(component_id=c.id, name=c.name, unit_price=1.0))])
    assert PriceCache(tmp_path).item_for(c) is None
    recent = datetime.now(timezone.utc) - timedelta(days=6)
    PriceCache(tmp_path, now=lambda: recent).put_items([(c, BomItem(component_id=c.id, name=c.name, unit_price=1.0))])
    assert PriceCache(tmp_path).item_for(c).unit_price == 1.0


def test_corrupt_file_is_empty(tmp_path):
    (tmp_path / FILE_NAME).write_text("{not json", encoding="utf-8")
    c = _design().components[0]
    cache = PriceCache(tmp_path)
    assert cache.item_for(c) is None
    assert cache.put_items([(c, BomItem(component_id=c.id, name=c.name, unit_price=1.0))]) == 1
    assert cache.item_for(c) is not None


def test_failures_not_cached_and_keys(tmp_path):
    c = _design().components[0]
    cache = PriceCache(tmp_path)
    assert cache.put_items([(c, BomItem(component_id=c.id, name=c.name))]) == 0
    assert not (tmp_path / FILE_NAME).exists()
    a = c.model_copy(update={"name": "ESP32 DevKit-V1", "key_specs": {}})
    b = c.model_copy(update={"name": "esp32 devkit v1", "key_specs": {}})
    m = c.model_copy(update={"key_specs": {"MPN": "ESP32-WROOM-32"}})
    assert part_key(a) == part_key(b) and part_key(m) == "mpn:esp32wroom32"
