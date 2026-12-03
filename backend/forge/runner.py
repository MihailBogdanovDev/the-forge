"""Runs a project through the graph, persisting and emitting events as it goes."""
from __future__ import annotations

import asyncio
import logging
from typing import Awaitable, Callable

from .graph import build_graph
from .llm import LLM
from .models import Project, StageStatus
from .nodes import NodeCtx
from .store import Store

log = logging.getLogger("forge.runner")

STOPPED_MESSAGE = "stopped"

OUTPUT_KEYS = ["brief", "prior_art", "design", "bom", "learning", "scene", "cad", "assessment", "guide"]


async def run_project(
    project: Project, *, llm: LLM, store: Store, emit_event: Callable[[dict], Awaitable[None]]
) -> Project:
    async def emit_stage(name: str, status: StageStatus) -> None:
        project.stages[name] = status
        await emit_event({"type": "stage", "stage": name, **status.model_dump(mode="json")})

    ctx = NodeCtx(llm=llm, store=store, project_id=project.id, inventory=store.load_inventory(), emit=emit_stage)
    graph = build_graph()
    try:
        async for update in graph.astream(
            {"prompt": project.prompt}, config={"configurable": {"ctx": ctx}}, stream_mode="updates"
        ):
            for _node, out in update.items():
                for key in OUTPUT_KEYS:
                    if out.get(key) is not None:
                        setattr(project, key, out[key])
                for name, st in (out.get("stages") or {}).items():
                    project.stages[name] = st
            if project.brief and project.brief.title:
                project.title = project.brief.title[:60]
            store.save(project)
            await emit_event({"type": "project", "project": project.model_dump(mode="json")})
        project.status = "error" if project.stages["intake"].state == "error" else "done"
    except asyncio.CancelledError:
        log.info("run %s stopped by user", project.id)
        project.status = "error"
        for st in project.stages.values():
            if st.state in ("pending", "running"):
                st.state, st.message = "error", STOPPED_MESSAGE
    except Exception as exc:  # noqa: BLE001
        log.exception("pipeline crashed")
        project.status = "error"
        for st in project.stages.values():
            if st.state in ("pending", "running"):
                st.state, st.message = "error", f"pipeline crashed: {exc}"
    store.save(project)
    await emit_event({"type": "project", "project": project.model_dump(mode="json")})
    await emit_event({"type": "done"})
    return project
