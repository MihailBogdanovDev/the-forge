import asyncio
import json

from forge.models import ScenePart
from forge.partlib import match, resolve
from forge.partlib.cache import PartlibCache
from forge.partlib.catalog import CatalogEntry
from forge.partlib.convert import ConvertResult


class FakeFetcher:
    def __init__(self):
        self.calls = 0

    async def get(self, url):
        self.calls += 1
        return b"step"


def _cand(rotate):
    entry = CatalogEntry(key="k1", tier="vendor", title="t", license="MIT", rotate_deg=rotate, size_mm=[10, 10, 10])
    return match.Candidate(tier="vendor", key="k1", source="url", location="https://x/y.step", entry=entry)


def test_rotation_change_triggers_reconvert(tmp_path, monkeypatch):
    cache, f = PartlibCache(tmp_path), FakeFetcher()
    rotations = []

    async def fake_convert(raw, glb, rotate):
        rotations.append(list(rotate))
        glb.parent.mkdir(parents=True, exist_ok=True)
        glb.write_bytes(b"glb")
        return ConvertResult(bbox_mm=[10.0, 10.0, 10.0], triangles=1, warnings=[])

    monkeypatch.setattr(resolve, "convert_step", fake_convert)
    part = ScenePart(id="p", label="p", size_mm=[10, 10, 10], position_mm=[0, 0, 0])
    cur = {"c": _cand([0, 0, 0])}
    monkeypatch.setattr(resolve, "candidates", lambda p, u: [cur["c"]])

    asyncio.run(resolve.resolve_part(part, cache, f))
    assert rotations == [[0, 0, 0]]
    asyncio.run(resolve.resolve_part(part, cache, f))
    assert len(rotations) == 1  # cache hit
    assert json.loads(cache.meta("vendor", "k1").read_text())["rotate_deg"] == [0, 0, 0]

    cur["c"] = _cand([90, 0, 0])
    asyncio.run(resolve.resolve_part(part, cache, f))
    assert rotations == [[0, 0, 0], [90, 0, 0]]
    asyncio.run(resolve.resolve_part(part, cache, f))
    assert len(rotations) == 2
