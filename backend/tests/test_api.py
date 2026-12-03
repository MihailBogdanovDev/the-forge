import asyncio

import httpx
import pytest

from forge.app import create_app, mark_interrupted
from forge.llm import MockLLM
from forge.models import new_project
from forge.store import Store


@pytest.fixture
def store(tmp_path):
    return Store(tmp_path)


@pytest.fixture
async def client(store, monkeypatch):
    monkeypatch.setenv("FORGE_MOCK_DELAY", "0")
    app = create_app(store=store, llm=MockLLM())
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c:
        yield c
        for t in list(app.state.tasks):
            await t


async def wait_done(client, pid, timeout=60):
    for _ in range(int(timeout / 0.1)):
        p = (await client.get(f"/api/projects/{pid}")).json()
        if p["status"] != "running":
            return p
        await asyncio.sleep(0.1)
    raise AssertionError("project never finished")


async def test_health(client):
    r = await client.get("/api/health")
    assert r.status_code == 200
    assert set(r.json()) == {"mock", "cad_available"}


async def test_create_and_get_project(client):
    r = await client.post("/api/projects", json={"prompt": "Smart plant watering station"})
    assert r.status_code == 200
    pid = r.json()["id"]
    assert r.json()["status"] == "running"
    done = await wait_done(client, pid)
    assert done["status"] == "done" and done["guide"]["steps"]
    listing = (await client.get("/api/projects")).json()
    assert [p["id"] for p in listing] == [pid]
    assert (await client.get("/api/projects/nope")).status_code == 404


async def test_create_blank_prompt_400(client):
    assert (await client.post("/api/projects", json={"prompt": "   "})).status_code == 400


async def test_events_after_completion(client):
    pid = (await client.post("/api/projects", json={"prompt": "plant waterer"})).json()["id"]
    await wait_done(client, pid)
    events = []
    async with client.stream("GET", f"/api/projects/{pid}/events") as r:
        assert r.status_code == 200
        async for line in r.aiter_lines():
            if line.startswith("event:"):
                events.append(line.split(":", 1)[1].strip())
    assert events == ["project", "done"]


async def test_events_live_stream(client):
    pid = (await client.post("/api/projects", json={"prompt": "plant waterer"})).json()["id"]
    events = []
    async with client.stream("GET", f"/api/projects/{pid}/events") as r:
        async for line in r.aiter_lines():
            if line.startswith("event:"):
                events.append(line.split(":", 1)[1].strip())
    assert events[0] == "project" and events[-1] == "done" and "stage" in events


async def test_file_route(client, store):
    pid = (await client.post("/api/projects", json={"prompt": "x"})).json()["id"]
    await wait_done(client, pid)
    (store.cad_dir(pid) / "enclosure.stl").write_bytes(b"solid x")
    r = await client.get(f"/api/projects/{pid}/files/enclosure.stl")
    assert r.status_code == 200 and r.content == b"solid x"


async def test_file_route_rejects_traversal(client):
    pid = (await client.post("/api/projects", json={"prompt": "x"})).json()["id"]
    assert (await client.get(f"/api/projects/{pid}/files/..%2Fproject.json")).status_code == 404
    assert (await client.get(f"/api/projects/{pid}/files/project.json")).status_code == 404
    assert (await client.get(f"/api/projects/{pid}/files/missing.stl")).status_code == 404


async def test_inventory_roundtrip(client):
    assert (await client.get("/api/inventory")).json() == {"items": []}
    body = {"items": [{"name": "ESP32", "qty": 2, "notes": "spare"}]}
    assert (await client.put("/api/inventory", json=body)).status_code == 200
    assert (await client.get("/api/inventory")).json() == body


async def test_cors_allows_frontend_origin(client):
    for origin in ("http://localhost:5180", "http://127.0.0.1:5180"):
        r = await client.get("/api/health", headers={"Origin": origin})
        assert r.headers.get("access-control-allow-origin") == origin


def test_mark_interrupted(store):
    p = new_project("x", mock=True)
    p.stages["intake"].state = "running"
    store.save(p)
    mark_interrupted(store)
    q = store.load(p.id)
    assert q.status == "error" and q.stages["intake"].state == "error" and "interrupted" in q.stages["intake"].message


async def test_stop_running_project(store, monkeypatch):
    monkeypatch.setenv("FORGE_MOCK_DELAY", "0.5")  # slow enough to stop mid-run
    app = create_app(store=store, llm=MockLLM())
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c:
        pid = (await c.post("/api/projects", json={"prompt": "a plant waterer"})).json()["id"]
        await asyncio.sleep(0.2)
        r = await c.post(f"/api/projects/{pid}/stop")
        assert r.status_code == 202
        for t in list(app.state.tasks):
            await t
        p = (await c.get(f"/api/projects/{pid}")).json()
        assert p["status"] == "error"
        assert any(s["message"] == "stopped" for s in p["stages"].values())
        assert all(s["state"] in ("done", "error", "skipped") for s in p["stages"].values())
        assert pid not in app.state.runs
        # stopping again: nothing to stop
        assert (await c.post(f"/api/projects/{pid}/stop")).status_code == 409


async def test_stop_unknown_project_404(client):
    assert (await client.post("/api/projects/nope/stop")).status_code == 404
