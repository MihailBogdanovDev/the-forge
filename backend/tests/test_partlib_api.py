import asyncio
import gzip
import json

import httpx
import pytest

from forge.app import create_app
from forge.llm import MockLLM
from forge.logbus import read_log
from forge.models import Asset, SceneAssets
from forge.nodes import models as models_node
from forge.partlib import cli
from forge.partlib.cache import PartlibCache
from forge.partlib.fetch import OfflineFetcher
from forge.partlib.kicad_index import KicadIndex
from forge.store import Store


async def _wait(c, pid, timeout=60):
    for _ in range(int(timeout / 0.1)):
        p = (await c.get(f"/api/projects/{pid}")).json()
        if p["status"] != "running":
            return p
        await asyncio.sleep(0.1)
    raise AssertionError("never finished")


@pytest.fixture
async def env(tmp_path, monkeypatch):
    monkeypatch.setenv("FORGE_MOCK_DELAY", "0")
    monkeypatch.setenv("FORGE_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setattr(models_node, "make_fetcher", lambda: OfflineFetcher())

    def no_library(key, dst):
        raise RuntimeError("library build disabled in test")

    monkeypatch.setattr("forge.partlib.library.build_library_model", no_library, raising=False)
    store = Store(tmp_path / "data")
    app = create_app(store=store, llm=MockLLM())
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c:
        yield c, store, app, PartlibCache(tmp_path / "data" / "partlib")
        for t in list(app.state.tasks):
            await t


async def _finished_project(c):
    pid = (await c.post("/api/projects", json={"prompt": "plant waterer"})).json()["id"]
    return pid, await _wait(c, pid)


async def test_partlib_static_serves_glb(env):
    c, _, _, cache = env
    cache.write_atomic(cache.glb("kicad", "a__b"), b"glTFfake")
    r = await c.get("/partlib/glb/kicad/a__b.glb")
    assert r.status_code == 200 and r.content == b"glTFfake"
    assert r.headers["content-type"].startswith("model/gltf-binary")
    assert (await c.get("/partlib/glb/kicad/nope.glb")).status_code == 404


async def test_offline_run_finishes_all_procedural(env, monkeypatch):
    c, store, _, _ = env
    pid, p = await _finished_project(c)
    assert p["stages"]["models"]["state"] == "done"
    assert p["models"]["parts"] and all(a["glb_url"] is None for a in p["models"]["parts"].values())
    assert any("built-in" in e.msg for e in read_log(store, pid) if e.stage == "models")


async def test_rerun_models_endpoint_updates_assets_and_emits_events(env, monkeypatch):
    c, store, app, _ = env
    pid, before = await _finished_project(c)
    first = next(iter(before["models"]["parts"]))

    async def fake_resolve(scene, cache, fetcher, concurrency=3):
        return SceneAssets(parts={
            p.id: Asset(tier="library", key="fake", glb_url="/partlib/glb/library/fake.glb", bbox_mm=list(p.size_mm))
            for p in scene.parts
        })

    monkeypatch.setattr(models_node, "resolve_scene", fake_resolve)
    r = await c.post(f"/api/projects/{pid}/models")
    assert r.status_code == 202
    after = await _wait(c, pid)
    assert after["models"]["parts"][first]["glb_url"] == "/partlib/glb/library/fake.glb"
    assert after["stages"]["models"]["state"] == "done" and after["stages"]["models"]["attempt"] == 2
    for s in ("intake", "design", "scene", "cad", "guide"):  # untouched
        assert after["stages"][s]["finished_at"] == before["stages"][s]["finished_at"]
    assert after["cad"] == before["cad"]
    assert after["status"] == "done"
    msgs = [(e.stage, e.msg) for e in read_log(store, pid)]
    assert msgs.count(("models", "started (attempt 2)")) == 1
    assert any(s == "models" and "library" in m for s, m in msgs)
    assert (await c.post("/api/projects/nope/models")).status_code == 404


async def test_rerun_models_emits_stage_events(env, monkeypatch):
    c, store, app, _ = env
    pid, _ = await _finished_project(c)
    seen: list[dict] = []

    # tap the event bus through the app's own subscription path
    import forge.runner as runner

    real = runner.rerun_stage

    async def spy(project, name, *, llm, store, emit_event):
        async def tap(ev):
            seen.append(ev)
            await emit_event(ev)
        return await real(project, name, llm=llm, store=store, emit_event=tap)

    monkeypatch.setattr("forge.app.rerun_stage", spy)
    assert (await c.post(f"/api/projects/{pid}/models")).status_code == 202
    await _wait(c, pid)
    for t in list(app.state.tasks):
        await t
    stage_states = [e["state"] for e in seen if e["type"] == "stage" and e["stage"] == "models"]
    assert stage_states == ["running", "done"]
    assert any(e["type"] == "log" for e in seen) or any(e["type"] == "project" for e in seen)
    assert seen[-1]["type"] == "done"


async def test_rerun_models_409_while_running(env, monkeypatch):
    c, _, _, _ = env
    pid, _ = await _finished_project(c)
    gate = asyncio.Event()

    async def slow(scene, cache, fetcher, concurrency=3):
        await gate.wait()
        return SceneAssets(parts={})

    monkeypatch.setattr(models_node, "resolve_scene", slow)
    assert (await c.post(f"/api/projects/{pid}/models")).status_code == 202
    await asyncio.sleep(0.3)  # let the task start
    assert (await c.post(f"/api/projects/{pid}/models")).status_code == 409
    assert (await c.post(f"/api/projects/{pid}/retry")).status_code == 409
    assert (await c.post(f"/api/projects/{pid}/stop")).status_code == 202
    await _wait(c, pid)


async def test_catalog_route_lists_entries_with_glb_url_when_cached(env):
    c, _, _, cache = env
    entries = (await c.get("/api/partlib/catalog")).json()
    assert entries and all(e["glb_url"] is None and e["bbox_mm"] is None for e in entries)
    assert {"key", "tier", "title", "glb_url", "bbox_mm", "size_mm", "license", "attribution"} <= set(entries[0])
    e0 = entries[0]
    cache.write_atomic(cache.glb(e0["tier"], e0["key"]), b"glTF")
    cache.write_atomic(cache.meta(e0["tier"], e0["key"]), json.dumps({"bbox_mm": [1, 2, 3]}).encode())
    got = next(e for e in (await c.get("/api/partlib/catalog")).json() if e["key"] == e0["key"])
    assert got["glb_url"] == f"/partlib/glb/{e0['tier']}/{e0['key']}.glb" and got["bbox_mm"] == [1, 2, 3]


def test_cli_add_copies_to_user_dir(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("FORGE_DATA_DIR", str(tmp_path))
    src = tmp_path / "x.step"
    src.write_bytes(b"ISO-10303")
    assert cli.main(["add", str(src), "--key", "My Board"]) == 0
    dst = tmp_path / "partlib" / "user" / "my_board.step"
    assert dst.read_bytes() == b"ISO-10303" and str(dst) in capsys.readouterr().out


def test_cli_credits_lists_meta(tmp_path, monkeypatch):
    monkeypatch.setenv("FORGE_DATA_DIR", str(tmp_path))
    cache = PartlibCache(tmp_path / "partlib")
    cache.write_atomic(cache.meta("vendor", "k1"), json.dumps(
        {"key": "k1", "tier": "vendor", "license": "MIT", "attribution": "Acme", "source_url": "https://x/y"}).encode())
    assert cli.main(["credits"]) == 0
    text = (tmp_path / "partlib" / "ATTRIBUTION.md").read_text(encoding="utf-8")
    assert "k1" in text and "MIT" in text and "Acme" in text


def test_cli_index_paginates_and_filters(tmp_path):
    def tree(path):
        return {"id": "x", "name": path.rsplit("/", 1)[-1], "type": "blob", "path": path}

    pages = {
        cli.TREE_URL: (
            [tree("LED_THT.3dshapes/LED_D5.0mm.step"), tree("LED_THT.3dshapes/LED_D5.0mm.wrl"),
             tree("README.md"), {"type": "tree", "path": "LED_THT.3dshapes"}],
            {"link": '<https://gitlab.com/page2>; rel="next"'},
        ),
        "https://gitlab.com/page2": (
            [tree("Button_Switch_THT.3dshapes/SW_PUSH_6mm.STEP"), tree("LED_THT.3dshapes/LED_D3.0mm.step"),
             tree("a/b/c.3dshapes/deep.step")],
            {},
        ),
    }

    def handler(request: httpx.Request) -> httpx.Response:
        body, headers = pages[str(request.url)]
        return httpx.Response(200, json=body, headers=headers)

    out = tmp_path / "idx.json.gz"
    client = httpx.Client(transport=httpx.MockTransport(handler))
    assert cli.cmd_index(type("A", (), {"out": str(out)})(), client=client) == 0
    assert json.loads(gzip.open(out, "rt").read()) == {"libs": {
        "Button_Switch_THT": ["SW_PUSH_6mm"], "LED_THT": ["LED_D3.0mm", "LED_D5.0mm"]}}
    idx = KicadIndex.load(out)
    assert idx.exists("led_tht", "led_d5.0mm") and not idx.exists("LED_THT", "README")


def test_cli_index_retries_429(tmp_path):
    calls = []

    def handler(request):
        calls.append(1)
        if len(calls) < 3:
            return httpx.Response(429)
        return httpx.Response(200, json=[{"type": "blob", "path": "L.3dshapes/n.step"}])

    client = httpx.Client(transport=httpx.MockTransport(handler))
    assert cli.fetch_index(client, sleep=lambda s: None) == {"L": ["n"]}
    assert len(calls) == 3
