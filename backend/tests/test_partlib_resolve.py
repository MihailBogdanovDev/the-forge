import asyncio

import pytest

from forge import llm
from forge.models import CadHint, Scene, ScenePart
from forge.nodes import models as node
from forge.partlib import convert as convert_mod
from forge.partlib import match, resolve
from forge.partlib.cache import PartlibCache
from forge.partlib.convert import ConvertError, ConvertResult
from forge.partlib.fetch import FetchError, HttpFetcher, LocalDirFetcher, OfflineFetcher
from forge.partlib.kicad_index import KicadIndex

build123d = pytest.importorskip("build123d")
from build123d import Box, Cylinder, Pos, export_step  # noqa: E402


@pytest.fixture(scope="module")
def step_bytes(tmp_path_factory):
    p = tmp_path_factory.mktemp("s") / "m.step"
    export_step(Box(20, 10, 5) + Pos(0, 0, 5) * Cylinder(2, 5), str(p))
    return p.read_bytes()  # bbox ~ 20 x 10 x 10 (any order)


class FakeFetcher:
    def __init__(self, data=b"", exc=None):
        self.data, self.exc, self.calls = data, exc, 0

    async def get(self, url):
        self.calls += 1
        if self.exc:
            raise self.exc
        return self.data


@pytest.fixture(autouse=True)
def env(monkeypatch):
    monkeypatch.setattr(match, "local_kicad_dir", lambda: None)
    idx = KicadIndex({"LED_THT": ["LED_D5.0mm"]})
    monkeypatch.setattr(KicadIndex, "load", classmethod(lambda cls, path=None: idx))


def part(pid="p1", size=(20, 10, 10), kicad="LED_THT/LED_D5.0mm", **kw):
    return ScenePart(id=pid, label=pid, size_mm=list(size), position_mm=[0, 0, 0],
                     cad=CadHint(kicad=kicad) if kicad else None, **kw)


def scene(*parts):
    return Scene(parts=list(parts), wires=[])


def test_resolves_kicad_hint_and_sets_glb_url(tmp_path, step_bytes):
    cache, f = PartlibCache(tmp_path), FakeFetcher(step_bytes)
    a = asyncio.run(resolve.resolve_part(part(), cache, f))
    assert a.tier == "kicad" and a.key == "LED_THT__LED_D5.0mm"
    assert a.glb_url == "/partlib/glb/kicad/LED_THT__LED_D5.0mm.glb"
    assert a.license.startswith("CC-BY-SA") and a.source_url.startswith("https://")
    assert sorted(round(v) for v in a.bbox_mm) == [10, 10, 20]
    assert cache.glb("kicad", a.key).is_file() and cache.meta("kicad", a.key).is_file()


def test_second_resolve_is_cache_hit_no_fetch_no_convert(tmp_path, step_bytes, monkeypatch):
    cache, f = PartlibCache(tmp_path), FakeFetcher(step_bytes)
    asyncio.run(resolve.resolve_part(part(), cache, f))
    assert f.calls == 1
    calls = []
    async def boom(*a, **k):
        calls.append(1)
        raise AssertionError("converted")
    monkeypatch.setattr(resolve, "convert_step", boom)
    a = asyncio.run(resolve.resolve_part(part(), cache, f))
    assert a.tier == "kicad" and f.calls == 1 and not calls


def test_two_parts_same_model_convert_once(tmp_path, step_bytes, monkeypatch):
    cache, f = PartlibCache(tmp_path), FakeFetcher(step_bytes)
    real = resolve.convert_step
    n = []
    async def counting(*a, **k):
        n.append(1)
        await asyncio.sleep(0.05)
        return await real(*a, **k)
    monkeypatch.setattr(resolve, "convert_step", counting)
    out = asyncio.run(resolve.resolve_scene(scene(part("a"), part("b")), cache, f))
    assert len(n) == 1 and f.calls == 1
    assert out.parts["a"].glb_url and out.parts["b"].glb_url


def test_fetch_error_falls_to_next_tier_with_note(tmp_path, monkeypatch):
    cache = PartlibCache(tmp_path)
    a = asyncio.run(resolve.resolve_part(part(), cache, FakeFetcher(exc=FetchError("HTTP 404"))))
    assert a.tier == "procedural" and a.glb_url is None
    assert "HTTP 404" in a.note and "kicad" in a.note


def test_fetch_error_then_library_tier(tmp_path, monkeypatch):
    import sys
    import types

    cache = PartlibCache(tmp_path)
    lib = resolve.Candidate(tier="library", key="libpart", source="script", location="libpart")
    kic = resolve.Candidate(tier="kicad", key="K__x", source="url", location="https://x/y.step")
    monkeypatch.setattr(resolve, "candidates", lambda p, d: [kic, lib])

    def build(key, dst):
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(b"glb")
        return ConvertResult(bbox_mm=[20, 10, 10], triangles=1, warnings=[])

    mod = types.ModuleType("forge.partlib.library")
    mod.build_library_model = build
    monkeypatch.setitem(sys.modules, "forge.partlib.library", mod)
    a = asyncio.run(resolve.resolve_part(part(), cache, FakeFetcher(exc=FetchError("offline"))))
    assert a.tier == "library" and a.glb_url == "/partlib/glb/library/libpart.glb"


def test_missing_library_module_is_a_miss(tmp_path, monkeypatch):
    lib = resolve.Candidate(tier="library", key="nokey", source="script", location="nokey")
    monkeypatch.setattr(resolve, "candidates", lambda p, d: [lib])
    monkeypatch.setitem(__import__("sys").modules, "forge.partlib.library", None)  # forces ImportError
    a = asyncio.run(resolve.resolve_part(part(), PartlibCache(tmp_path), FakeFetcher()))
    assert a.tier == "procedural" and "library model not available" in a.note


def test_size_ratio_over_3_rejected(tmp_path, step_bytes):
    cache = PartlibCache(tmp_path)
    a = asyncio.run(resolve.resolve_part(part(size=(100, 100, 100)), cache, FakeFetcher(step_bytes)))
    assert a.tier == "procedural" and "size mismatch" in a.note
    assert cache.glb("kicad", "LED_THT__LED_D5.0mm").is_file()  # kept for other parts


def test_oversize_download_rejected(tmp_path, monkeypatch):
    import httpx
    big = b"x" * 5000
    transport = httpx.MockTransport(lambda req: httpx.Response(200, content=big))
    real = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient", lambda **k: real(transport=transport, **k))
    with pytest.raises(FetchError):
        asyncio.run(HttpFetcher(max_bytes=1000).get("https://x/y.step"))
    transport2 = httpx.MockTransport(lambda req: httpx.Response(404))
    monkeypatch.setattr(httpx, "AsyncClient", lambda **k: real(transport=transport2, **k))
    with pytest.raises(FetchError):
        asyncio.run(HttpFetcher().get("https://x/y.step"))


def test_local_dir_and_offline_fetchers(tmp_path):
    (tmp_path / "a b.step").write_bytes(b"1")
    assert asyncio.run(LocalDirFetcher(tmp_path).get("https://h/p/a%20b.step")) == b"1"
    with pytest.raises(FetchError):
        asyncio.run(LocalDirFetcher(tmp_path).get("https://h/p/none.step"))
    with pytest.raises(FetchError):
        asyncio.run(OfflineFetcher().get("https://h/x"))


def test_node_never_raises_on_total_failure(tmp_path, monkeypatch):
    monkeypatch.setattr(node, "default_cache", lambda: PartlibCache(tmp_path))
    monkeypatch.setattr(node, "make_fetcher", lambda: FakeFetcher(exc=FetchError("down")))
    async def bad(*a, **k):
        raise ConvertError("nope")
    monkeypatch.setattr(resolve, "convert_step", bad)
    s = scene(part("a"), part("b", kicad=None))
    out = asyncio.run(node.run({"scene": s}, None))
    assert all(a.tier == "procedural" and a.glb_url is None for a in out["models"].parts.values())
    # even an unexpected escape from the resolver
    async def explode(*a, **k):
        raise RuntimeError("boom")
    monkeypatch.setattr(node, "resolve_scene", explode)
    out = asyncio.run(node.run({"scene": s}, None))
    assert set(out["models"].parts) == {"a", "b"}


def test_node_mock_mode_offline(tmp_path, monkeypatch):
    monkeypatch.setenv("FORGE_MOCK", "1")
    monkeypatch.setattr(node, "DEMO_DATA_DIR", tmp_path / "none")
    assert isinstance(node.make_fetcher(), OfflineFetcher)
    monkeypatch.setattr(node, "default_cache", lambda: PartlibCache(tmp_path / "c"))
    out = asyncio.run(node.run({"scene": scene(part("a"))}, None))
    assert out["models"].parts["a"].tier == "procedural"
    assert "offline" in out["models"].parts["a"].note


def _lib_cand_for_eink(monkeypatch, bbox):
    import sys
    import types

    def build(key, dst):
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(b"glb")
        return ConvertResult(bbox_mm=bbox, triangles=1, warnings=[])

    mod = types.ModuleType("forge.partlib.library")
    mod.build_library_model = build
    monkeypatch.setitem(sys.modules, "forge.partlib.library", mod)
    lib = resolve.Candidate(tier="library", key="epaper_29_module", source="script",
                            location="epaper_29_module", implicit=True)
    monkeypatch.setattr(resolve, "candidates", lambda p, d: [lib])


def test_implicit_library_rejected_when_size_off(tmp_path, monkeypatch):
    _lib_cand_for_eink(monkeypatch, [89, 7, 38])
    a = asyncio.run(resolve.resolve_part(part(size=(40, 5, 30), kicad=None, model="display_eink"),
                                         PartlibCache(tmp_path), FakeFetcher()))
    assert a.tier == "procedural" and "size mismatch (implicit)" in a.note


def test_implicit_library_accepted_when_size_close_and_noted(tmp_path, monkeypatch):
    _lib_cand_for_eink(monkeypatch, [89, 7, 38])
    a = asyncio.run(resolve.resolve_part(part(size=(88, 7, 38), kicad=None, model="display_eink"),
                                         PartlibCache(tmp_path), FakeFetcher()))
    assert a.tier == "library" and "implicit match" in a.note


def test_explicit_candidate_keeps_3x_limit():
    assert resolve._size_problem([89, 7, 38], [40, 5, 30]) is None
    assert resolve._size_problem([89, 7, 38], [40, 5, 30], True)


def test_implicit_small_part_uses_explicit_limit():
    assert resolve._size_problem([10.2, 2.5, 2.5], [6.3, 2.5, 2.5], True) is None
    assert resolve._size_problem([89, 7, 38], [40, 5, 30], True)  # large part keeps 1.6
