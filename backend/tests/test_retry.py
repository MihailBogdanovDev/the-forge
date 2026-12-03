import asyncio
from datetime import datetime

import httpx
import pytest

from forge.app import create_app
from forge.llm import MockLLM, StageError
from forge.logbus import read_log
from forge.models import STAGES
from forge.store import Store


class FailDesignOnce(MockLLM):
    def __init__(self):
        self.failed = False

    async def structured(self, *, stage, **kw):
        if stage == "design" and not self.failed:
            self.failed = True
            raise StageError("Design ran out of output room twice")
        return await super().structured(stage=stage, **kw)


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
    store = Store(tmp_path)
    app = create_app(store=store, llm=FailDesignOnce())
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c:
        yield c, store, app
        for t in list(app.state.tasks):
            await t


async def test_retry_keeps_done_stages(env):
    c, store, app = env
    pid = (await c.post("/api/projects", json={"prompt": "plant waterer"})).json()["id"]
    failed = await _wait(c, pid)
    assert failed["status"] == "error"
    assert failed["stages"]["design"]["state"] == "error"
    assert failed["stages"]["source_parts"]["state"] == "skipped"
    assert failed["design"] is None
    seq_before = max(e.seq for e in read_log(store, pid))

    r = await c.post(f"/api/projects/{pid}/retry")
    assert r.status_code == 202 and r.json()["status"] == "running"
    done = await _wait(c, pid)
    assert done["status"] == "done"
    for s in ("intake", "research"):
        assert done["stages"][s]["attempt"] == 1
        assert done["stages"][s]["finished_at"] == failed["stages"][s]["finished_at"]
    assert done["stages"]["design"]["attempt"] == 2 and done["stages"]["design"]["state"] == "done"
    assert done["stages"]["guide"]["state"] == "done" and done["guide"]["steps"]
    assert done["brief"] and done["prior_art"]
    seqs = [e.seq for e in read_log(store, pid)]
    assert seqs == list(range(1, len(seqs) + 1)) and seqs[-1] > seq_before
    msgs = [e.msg for e in read_log(store, pid)]
    assert any("retry" in m.lower() for m in msgs)


async def test_retry_running_409(env, monkeypatch):
    c, _, app = env
    monkeypatch.setenv("FORGE_MOCK_DELAY", "0.5")
    pid = (await c.post("/api/projects", json={"prompt": "x"})).json()["id"]
    assert (await c.post(f"/api/projects/{pid}/retry")).status_code == 409
    await c.post(f"/api/projects/{pid}/stop")


async def test_retry_unknown_404(env):
    c, _, _ = env
    assert (await c.post("/api/projects/nope/retry")).status_code == 404


async def test_mock_run_logs_and_zero_cost(tmp_path, monkeypatch):
    monkeypatch.setenv("FORGE_MOCK_DELAY", "0")
    store = Store(tmp_path)
    app = create_app(store=store, llm=MockLLM())
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c:
        pid = (await c.post("/api/projects", json={"prompt": "plant waterer"})).json()["id"]
        p = await _wait(c, pid)
        for t in list(app.state.tasks):
            await t
    assert p["usage"]["cost_usd"] == 0
    stages_logged = {e.stage for e in read_log(store, pid)}
    assert {s for s in STAGES if p["stages"][s]["state"] == "done"} <= stages_logged
