import httpx

from forge.app import create_app
from forge.llm import MockLLM
from forge.logbus import ProjectLog, add_usage, log, read_log, use_project_log, use_stage
from forge.models import Usage, new_project
from forge.store import Store


def test_log_seq_persists(tmp_path):
    store = Store(tmp_path)
    p1 = ProjectLog(store, "abc")
    for i in range(3):
        p1.write("info", f"line {i}")
    p2 = ProjectLog(store, "abc")
    assert p2.write("info", "next").seq == 4
    assert [e.seq for e in read_log(store, "abc")] == [1, 2, 3, 4]


def test_log_noop_outside_run():
    log("info", "nothing happens")
    add_usage(Usage(input_tokens=5))


def test_context_log_uses_stage(tmp_path):
    store = Store(tmp_path)
    plog = ProjectLog(store, "abc")
    with use_project_log(plog):
        log("info", "pipeline")
        with use_stage("design") as acc:
            log("warn", "in stage", k=1)
            add_usage(Usage(input_tokens=3, cost_usd=0.5))
            add_usage(Usage(input_tokens=4, cost_usd=0.25))
    entries = read_log(store, "abc")
    assert [(e.stage, e.level) for e in entries] == [(None, "info"), ("design", "warn")]
    assert entries[1].data == {"k": 1}
    assert acc.input_tokens == 7 and acc.cost_usd == 0.75


async def test_log_endpoint_and_sse(tmp_path, monkeypatch):
    monkeypatch.setenv("FORGE_MOCK_DELAY", "0")
    store = Store(tmp_path)
    app = create_app(store=store, llm=MockLLM())
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c:
        pid = (await c.post("/api/projects", json={"prompt": "plant waterer"})).json()["id"]
        seen = []
        async with c.stream("GET", f"/api/projects/{pid}/events") as r:
            async for line in r.aiter_lines():
                if line.startswith("event:"):
                    seen.append(line.split(":", 1)[1].strip())
        assert "log" in seen
        for t in list(app.state.tasks):
            await t
        entries = (await c.get(f"/api/projects/{pid}/log")).json()
        assert entries and [e["seq"] for e in entries] == list(range(1, len(entries) + 1))
        assert (await c.get("/api/projects/nope/log")).status_code == 404
    other = new_project("x", mock=True)
    store.save(other)
    assert read_log(store, other.id) == []
