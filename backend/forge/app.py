"""FastAPI app: REST + SSE (spec 5.5)."""
from __future__ import annotations

import asyncio
import json
import re
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sse_starlette.sse import EventSourceResponse

from .cad.runner import cad_available
from .env import load_env
from .events import EventBus
from .llm import LLM, MockLLM, get_llm, is_mock_mode
from .models import Inventory, Project, ProjectSummary, new_project
from .runner import run_project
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

        async def emit(event: dict) -> None:
            await bus.publish(project.id, event)

        task = asyncio.create_task(run_project(project, llm=the_llm, store=store, emit_event=emit))
        app.state.tasks.add(task)
        app.state.runs[project.id] = task
        task.add_done_callback(app.state.tasks.discard)
        task.add_done_callback(lambda _t, pid=project.id: app.state.runs.pop(pid, None))
        return project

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
