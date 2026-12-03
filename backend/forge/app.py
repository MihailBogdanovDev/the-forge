"""FastAPI app: REST + SSE (spec 5.5)."""
from __future__ import annotations

import asyncio
import json
import re
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from sse_starlette.sse import EventSourceResponse

from .cad.runner import cad_available
from .env import load_env
from .events import EventBus
from .llm import LLM, MockLLM, get_llm, is_mock_mode
from .logbus import read_log
from .models import STAGES, Inventory, LogEntry, Project, ProjectSummary, StageStatus, new_project
from .partlib.cache import default_cache
from .partlib.catalog import load_catalog
from .runner import STAGE_OUTPUT, rerun_stage, run_project
from .store import Store, default_store

FILE_RE = re.compile(r"^[\w.-]+\.(stl|glb)$")
CORS_ORIGINS = ["http://localhost:5180", "http://127.0.0.1:5180"]


class CreateProject(BaseModel):
    prompt: str


def mark_interrupted(store: Store) -> None:
    """Projects left 'running' by a server restart can never finish: flag them."""
    for s in store.list():
        if s.status != "running":
            continue
        p = store.load(s.id)
        p.status = "error"
        for st in p.stages.values():
            if st.state in ("pending", "running"):
                st.state, st.message = "error", "interrupted"
        store.save(p)


def create_app(store: Store | None = None, llm: LLM | None = None) -> FastAPI:
    store = store or default_store()
    bus = EventBus()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        mark_interrupted(store)
        yield

    app = FastAPI(title="The Forge", lifespan=lifespan)
    app.state.tasks = set()
    app.state.runs = {}  # project id -> running asyncio.Task
    app.add_middleware(CORSMiddleware, allow_origins=CORS_ORIGINS, allow_methods=["*"], allow_headers=["*"])

    cache = default_cache()  # resolved at creation so FORGE_DATA_DIR is respected
    glb_dir = cache.root / "glb"
    glb_dir.mkdir(parents=True, exist_ok=True)

    class _GlbFiles(StaticFiles):
        def file_response(self, *a, **kw):
            resp = super().file_response(*a, **kw)
            resp.headers["content-type"] = "model/gltf-binary"
            return resp

    app.mount("/partlib/glb", _GlbFiles(directory=glb_dir), name="partlib-glb")

    def get_project(id: str) -> Project:
        try:
            return store.load(id)
        except KeyError:
            raise HTTPException(404, "project not found")

    @app.get("/api/health")
    async def health():
        return {"mock": is_mock_mode() if llm is None else isinstance(llm, MockLLM), "cad_available": cad_available()}

    @app.get("/api/projects", response_model=list[ProjectSummary])
    async def list_projects():
        return store.list()

    @app.post("/api/projects", response_model=Project)
    async def create_project(body: CreateProject):
        prompt = body.prompt.strip()
        if not prompt:
            raise HTTPException(400, "prompt must not be blank")
        the_llm = llm or get_llm()
        project = new_project(prompt, mock=isinstance(the_llm, MockLLM))
        store.save(project)

        launch(project, the_llm)
        return project

    def launch(project: Project, the_llm: LLM, keep: frozenset[str] = frozenset()) -> None:
        async def emit(event: dict) -> None:
            await bus.publish(project.id, event)

        task = asyncio.create_task(run_project(project, llm=the_llm, store=store, emit_event=emit, keep=keep))
        app.state.tasks.add(task)
        app.state.runs[project.id] = task
        task.add_done_callback(app.state.tasks.discard)
        task.add_done_callback(lambda _t, pid=project.id: app.state.runs.pop(pid, None))

    @app.post("/api/projects/{id}/retry", status_code=202, response_model=Project)
    async def retry_project(id: str):
        project = get_project(id)
        task = app.state.runs.get(id)
        if task is not None and not task.done():
            raise HTTPException(409, "project is already running")
        keep = frozenset(s for s, st in project.stages.items() if st.state == "done")
        for name in STAGES:  # everything not done restarts clean, with attempt + 1
            if name in keep:
                continue
            old = project.stages.get(name)
            project.stages[name] = StageStatus(attempt=(old.attempt if old else 1) + 1)
            setattr(project, STAGE_OUTPUT[name], None)
        project.status = "running"
        store.save(project)
        launch(project, llm or get_llm(), keep)
        return project

    @app.post("/api/projects/{id}/models", status_code=202, response_model=Project)
    async def rerun_models(id: str):
        project = get_project(id)
        task = app.state.runs.get(id)
        if task is not None and not task.done():
            raise HTTPException(409, "project is already running")
        if project.scene is None:
            raise HTTPException(409, "project has no scene to resolve models for")
        project.status = "running"
        store.save(project)

        async def emit(event: dict) -> None:
            await bus.publish(project.id, event)

        task = asyncio.create_task(
            rerun_stage(project, "models", llm=llm or get_llm(), store=store, emit_event=emit)
        )
        app.state.tasks.add(task)
        app.state.runs[id] = task
        task.add_done_callback(app.state.tasks.discard)
        task.add_done_callback(lambda _t, pid=id: app.state.runs.pop(pid, None))
        return project

    @app.get("/api/partlib/catalog")
    async def partlib_catalog():
        out = []
        for e in load_catalog():
            glb_url, bbox = None, None
            if cache.glb(e.tier, e.key).is_file():
                glb_url = cache.url(e.tier, e.key)
                try:
                    bbox = json.loads(cache.meta(e.tier, e.key).read_text(encoding="utf-8")).get("bbox_mm")
                except (OSError, ValueError):
                    bbox = None
            out.append({
                "key": e.key, "tier": e.tier, "title": e.title, "glb_url": glb_url, "bbox_mm": bbox,
                "size_mm": e.size_mm, "license": e.license, "attribution": e.attribution,
            })
        return out

    @app.get("/api/projects/{id}/log", response_model=list[LogEntry])
    async def project_log(id: str):
        get_project(id)
        return read_log(store, id)

    @app.post("/api/projects/{id}/stop", status_code=202)
    async def stop_project(id: str):
        get_project(id)
        task = app.state.runs.get(id)
        if task is None or task.done():
            raise HTTPException(409, "project is not running")
        task.cancel()
        return {"stopping": True}

    @app.get("/api/projects/{id}", response_model=Project)
    async def read_project(id: str):
        return get_project(id)

    @app.get("/api/projects/{id}/events")
    async def events(id: str):
        get_project(id)
        sub = bus.subscribe(id)  # subscribe before reading state: no gap

        async def stream():
            try:
                current = store.load(id)
                yield {"event": "project", "data": current.model_dump_json()}
                if current.status != "running":
                    yield {"event": "done", "data": "{}"}
                    return
                async for ev in sub:
                    yield {"event": ev["type"], "data": json.dumps(ev)}
                    if ev["type"] == "done":
                        return
            finally:
                await sub.aclose()

        return EventSourceResponse(stream(), ping=15)

    @app.get("/api/projects/{id}/files/{name}")
    async def get_file(id: str, name: str):
        if not FILE_RE.match(name):
            raise HTTPException(404, "not found")
        try:
            pdir = store.project_dir(id)
        except KeyError:
            raise HTTPException(404, "not found")
        path = pdir / "cad" / name
        if not path.is_file():
            raise HTTPException(404, "not found")
        media = "model/stl" if name.endswith(".stl") else "model/gltf-binary"
        return FileResponse(path, media_type=media, filename=name)

    @app.get("/api/inventory", response_model=Inventory)
    async def get_inventory():
        return store.load_inventory()

    @app.put("/api/inventory", response_model=Inventory)
    async def put_inventory(inv: Inventory):
        store.save_inventory(inv)
        return inv

    return app


load_env()
app = create_app()
