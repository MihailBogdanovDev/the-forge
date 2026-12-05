import pytest

from forge.cad.runner import cad_available
from forge.graph import build_graph
from forge.llm import MSG_NO_CREDITS, FatalApiError, MockLLM, StageError, _classify_api_error
from forge.models import STAGES, Inventory, InventoryItem, new_project
from forge.runner import run_project
from forge.store import Store


@pytest.fixture(autouse=True)
def _nodelay(monkeypatch):
    monkeypatch.setenv("FORGE_MOCK_DELAY", "0")


async def run(tmp_path, llm=None, inventory=None):
    store = Store(tmp_path)
    if inventory:
        store.save_inventory(inventory)
    project = new_project("Smart plant watering station", mock=True)
    store.save(project)
    events: list[dict] = []

    async def emit(e):
        events.append(e)

    result = await run_project(project, llm=llm or MockLLM(), store=store, emit_event=emit)
    return result, events, store


async def test_mock_run_completes_all_stages(tmp_path):
    p, _, store = await run(tmp_path)
    for s in STAGES:
        if s == "cad":
            assert p.stages[s].state == ("done" if cad_available() else "skipped")
        else:
            assert p.stages[s].state == "done", (s, p.stages[s].message)
    assert p.status == "done"
    for key in ("brief", "prior_art", "design", "bom", "learning", "scene", "assessment", "guide"):
        assert getattr(p, key) is not None, key
    if cad_available():
        assert p.cad.stl_url == f"/api/projects/{p.id}/files/enclosure.stl"
        assert p.cad.glb_url.endswith("enclosure.glb")
        assert (store.cad_dir(p.id) / "enclosure.stl").is_file()
    assert store.load(p.id).status == "done"


async def test_events_emitted_in_order(tmp_path):
    p, events, _ = await run(tmp_path)
    stage_events = [e for e in events if e["type"] == "stage"]
    first_intake = next(e for e in stage_events if e["stage"] == "intake")
    assert first_intake["state"] == "running"
    assert events[-1]["type"] == "done"
    idx = {(e["stage"], e["state"]): i for i, e in reversed(list(enumerate(stage_events)))}
    assert idx[("guide", "done")] > idx[("assess", "done")]
    assert any(e["type"] == "project" for e in events)


class FailingLearn(MockLLM):
    async def structured(self, *, stage, **kw):
        if stage == "learn":
            raise StageError("boom")
        return await super().structured(stage=stage, **kw)


async def test_failing_stage_isolated(tmp_path):
    p, _, _ = await run(tmp_path, llm=FailingLearn())
    assert p.stages["learn"].state == "error" and "boom" in p.stages["learn"].message
    assert p.stages["guide"].state == "done" and p.stages["assess"].state == "done"
    assert p.learning is None
    assert p.status == "done"


class FailingIntake(MockLLM):
    async def structured(self, *, stage, **kw):
        if stage == "intake":
            raise StageError("no brief")
        return await super().structured(stage=stage, **kw)


async def test_intake_failure_skips_everything(tmp_path):
    p, _, _ = await run(tmp_path, llm=FailingIntake())
    assert p.stages["intake"].state == "error"
    assert all(p.stages[s].state == "skipped" for s in STAGES if s != "intake")
    assert p.status == "error"


async def test_owned_inventory_marks_bom(tmp_path):
    inv = Inventory(items=[InventoryItem(name="ESP32")])
    p, _, _ = await run(tmp_path, inventory=inv)
    esp = next(i for i in p.bom.items if i.component_id == "esp32")
    assert esp.owned
    assert p.bom.total_excluding_owned < p.bom.total_estimate
    assert next(c for c in p.design.components if c.id == "esp32").owned


async def test_graph_compiles():
    assert build_graph() is not None


async def test_graph_order(tmp_path):
    if not cad_available():
        pytest.skip("build123d not installed")
    p, _, store = await run(tmp_path)
    assert p.stages["cad"].started_at >= p.stages["scene"].finished_at
    assert p.stages["assess"].started_at >= p.stages["cad"].finished_at
    assert p.scene.enclosure is not None
    assert p.cad.fallback is False and p.cad.lid_glb_url.endswith("lid.glb")
    for n in ("enclosure.stl", "enclosure.glb", "lid.stl", "lid.glb"):
        assert (store.cad_dir(p.id) / n).is_file(), n


async def test_cad_skipped_when_scene_fails(tmp_path):
    class FailingScene(MockLLM):
        async def structured(self, *, stage, **kw):
            if stage == "scene":
                raise StageError("scene boom")
            return await super().structured(stage=stage, **kw)

    p, _, _ = await run(tmp_path, llm=FailingScene())
    assert p.stages["scene"].state == "error"
    assert p.stages["cad"].state == "skipped" and "scene" in p.stages["cad"].message
    assert p.stages["assess"].state == "done" and p.stages["guide"].state == "done"


class FatalFrom(MockLLM):
    """Raises FatalApiError for every structured/research call from `stage` on; counts calls per stage."""

    def __init__(self, stage):
        super().__init__()
        self.fatal_stage = stage
        self.calls: list[str] = []

    async def structured(self, *, stage, **kw):
        self.calls.append(stage)
        if stage == self.fatal_stage:
            raise FatalApiError(MSG_NO_CREDITS)
        return await super().structured(stage=stage, **kw)

    async def research(self, *, stage, **kw):
        self.calls.append(stage)
        if stage == self.fatal_stage:
            raise FatalApiError(MSG_NO_CREDITS)
        return await super().research(stage=stage, **kw)


async def test_fatal_api_error_stops_later_stages(tmp_path):
    llm = FatalFrom("source_parts")
    p, events, store = await run(tmp_path, llm=llm)
    assert p.stages["source_parts"].state == "error" and "credits" in p.stages["source_parts"].message
    for s in ("assess", "guide"):
        assert p.stages[s].state == "skipped" and p.stages[s].message.startswith("not run:"), s
        assert s not in llm.calls
    assert p.status == "error"
    assert store.load(p.id).status == "error"
    text = " ".join(str(e) for e in events)
    assert "run stopped: Out of Anthropic API credits" in text and "run finished: done" not in text


def test_classify_api_error():
    import anthropic
    import httpx

    def err(cls, status, msg):
        resp = httpx.Response(status, request=httpx.Request("POST", "http://x"))
        return cls(msg, response=resp, body=None)

    credit = _classify_api_error(err(anthropic.BadRequestError, 400, "Your credit balance is too low to access the API"))
    assert isinstance(credit, FatalApiError) and "credits" in str(credit)
    plain = _classify_api_error(err(anthropic.BadRequestError, 400, "messages.0: bad thing"))
    assert type(plain) is StageError and "bad thing" in str(plain)
    assert isinstance(_classify_api_error(err(anthropic.AuthenticationError, 401, "invalid x-api-key")), FatalApiError)
    assert isinstance(_classify_api_error(err(anthropic.PermissionDeniedError, 403, "nope")), FatalApiError)


async def test_partial_failure_still_done_and_logged(tmp_path):
    class FailingScene2(MockLLM):
        async def structured(self, *, stage, **kw):
            if stage == "scene":
                raise StageError("scene boom")
            return await super().structured(stage=stage, **kw)

    p, events, _ = await run(tmp_path, llm=FailingScene2())
    assert p.status == "done"
    lines = [e["message"] for e in events if e.get("type") == "log" and "run finished" in str(e.get("message", ""))]
    if not lines:  # event shape fallback
        lines = [str(e) for e in events if "run finished" in str(e)]
    assert lines and "scene" in lines[-1] and "stages failed" in lines[-1]
