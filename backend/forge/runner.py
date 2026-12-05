"""Runs a project through the graph, persisting and emitting events as it goes."""
from __future__ import annotations

import asyncio
import logging
from typing import Awaitable, Callable

from . import logbus
from .graph import build_graph
from .llm import LLM
from .models import Project, StageStatus, Usage
from .nodes import NodeCtx
from .store import Store

log = logging.getLogger("forge.runner")

STOPPED_MESSAGE = "stopped"

OUTPUT_KEYS = ["brief", "prior_art", "design", "bom", "learning", "scene", "models", "cad", "assessment", "guide"]
# stage -> Project field it produces
STAGE_OUTPUT = {
    "intake": "brief", "research": "prior_art", "design": "design", "source_parts": "bom",
    "learn": "learning", "scene": "scene", "models": "models", "cad": "cad", "assess": "assessment", "guide": "guide",
}


def _sum_usage(project: Project, base: Usage) -> None:
    total = base.model_copy()
    for st in project.stages.values():
        if st.usage:
            total.add(st.usage)
    project.usage = total


async def run_project(
    project: Project, *, llm: LLM, store: Store, emit_event: Callable[[dict], Awaitable[None]],
    keep: set[str] = frozenset(),
) -> Project:
    keep = frozenset(keep)
    # Cost already spent on stages that will rerun stays in the run total.
    base = project.usage.model_copy()
    for name in keep:
        if (st := project.stages.get(name)) and st.usage:
            base.sub(st.usage)

    async def emit_stage(name: str, status: StageStatus) -> None:
        project.stages[name] = status
        await emit_event({"type": "stage", "stage": name, **status.model_dump(mode="json")})

    plog = logbus.ProjectLog(store, project.id, emit_event)
    ctx = NodeCtx(
        llm=llm, store=store, project_id=project.id, inventory=store.load_inventory(), emit=emit_stage,
        attempts={n: st.attempt for n, st in project.stages.items()}, keep=keep,
    )
    initial: dict = {"prompt": project.prompt}
    for name in keep:
        field = STAGE_OUTPUT[name]
        if getattr(project, field) is not None:
            initial[field] = getattr(project, field)
    graph = build_graph()
    with logbus.use_project_log(plog):
        if keep:
            todo = [s for s in project.stages if s not in keep]
            plog.log("info", f"retry started: rerunning {', '.join(todo) or 'nothing'}", keep=sorted(keep))
        else:
            plog.log("info", f"run started: {project.prompt[:200]}")
        try:
            async for update in graph.astream(
                initial, config={"configurable": {"ctx": ctx}}, stream_mode="updates"
            ):
                for _node, out in update.items():
                    for key in OUTPUT_KEYS:
                        if out.get(key) is not None:
                            setattr(project, key, out[key])
                    for name, st in (out.get("stages") or {}).items():
                        project.stages[name] = st
                if project.brief and project.brief.title:
                    project.title = project.brief.title[:60]
                _sum_usage(project, base)
                store.save(project)
                await emit_event({"type": "project", "project": project.model_dump(mode="json")})
            ok = all(project.stages[s].state == "done" for s in ("intake", "design"))
            project.status = "done" if ok and not ctx.fatal else "error"
        except asyncio.CancelledError:
            log.info("run %s stopped by user", project.id)
            plog.log("warn", "stop requested")
            project.status = "error"
            for st in project.stages.values():
                if st.state in ("pending", "running"):
                    st.state, st.message = "error", STOPPED_MESSAGE
        except Exception as exc:  # noqa: BLE001
            log.exception("pipeline crashed")
            plog.log("error", f"pipeline crashed: {exc}")
            project.status = "error"
            for st in project.stages.values():
                if st.state in ("pending", "running"):
                    st.state, st.message = "error", f"pipeline crashed: {exc}"
        _sum_usage(project, base)
        total = f"total ${project.usage.cost_usd:.4f}"
        failed = [
            n for n, st in project.stages.items()
            if st.state == "error" or (st.state == "skipped" and st.message.startswith(("needs", "not run")))
        ]
        if ctx.fatal:
            line = f"run stopped: {ctx.fatal} · {total}"
        elif project.status == "done" and failed:
            line = f"run finished: done with {len(failed)} stages failed ({', '.join(failed)}) · {total}"
        else:
            line = f"run finished: {project.status} · {total}"
        plog.log(
            "info" if project.status == "done" and not failed else "error", line,
            status=project.status, cost_usd=project.usage.cost_usd,
        )
    await plog.flush()
    store.save(project)
    await emit_event({"type": "project", "project": project.model_dump(mode="json")})
    await emit_event({"type": "done"})
    return project


async def rerun_stage(
    project: Project, name: str, *, llm: LLM, store: Store, emit_event: Callable[[dict], Awaitable[None]],
) -> Project:
    """Re-run a single deterministic stage (no LLM cost) and leave every other stage's output/status untouched."""
    from .graph import REQUIRES, _NODES, stage_node  # noqa: PLC0415

    field = STAGE_OUTPUT[name]
    old = project.stages.get(name)
    attempt = (old.attempt if old else 1) + 1
    project.stages[name] = StageStatus(attempt=attempt)
    project.status = "running"
    store.save(project)

    async def emit_stage(n: str, status: StageStatus) -> None:
        project.stages[n] = status
        await emit_event({"type": "stage", "stage": n, **status.model_dump(mode="json")})

    plog = logbus.ProjectLog(store, project.id, emit_event)
    ctx = NodeCtx(
        llm=llm, store=store, project_id=project.id, inventory=store.load_inventory(), emit=emit_stage,
        attempts={name: attempt},
    )
    state ={k: getattr(project, STAGE_OUTPUT[k]) for k in REQUIRES[name] if getattr(project, STAGE_OUTPUT[k]) is not None}
    node = stage_node(name, _NODES[name].run, REQUIRES[name])
    with logbus.use_project_log(plog):
        plog.log("info", f"re-resolving {name}")
        try:
            out = await node(state, {"configurable": {"ctx": ctx}})
            if out.get(field) is not None:
                setattr(project, field, out[field])
            for n, st in (out.get("stages") or {}).items():
                project.stages[n] = st
        except asyncio.CancelledError:
            plog.log("warn", "stop requested")
            st = project.stages.get(name)
            if st and st.state in ("pending", "running"):
                st.state, st.message = "error", STOPPED_MESSAGE
        except Exception as exc:  # noqa: BLE001
            log.exception("stage rerun crashed")
            plog.log("error", f"{name} rerun crashed: {exc}")
            project.stages[name] = StageStatus(state="error", message=str(exc), attempt=attempt)
        ok = all(project.stages[s].state == "done" for s in ("intake", "design"))
        project.status = "done" if ok and not ctx.fatal else "error"
        if ctx.fatal:
            plog.log("error", f"run stopped: {ctx.fatal}")
        await emit_event({"type": "project", "project": project.model_dump(mode="json")})
    await plog.flush()
    store.save(project)
    await emit_event({"type": "project", "project": project.model_dump(mode="json")})
    await emit_event({"type": "done"})
    return project
