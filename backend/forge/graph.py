"""LangGraph pipeline: intake -> research -> design -> {source_parts, learn, scene -> models -> cad} -> assess -> guide."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Annotated, Any, Awaitable, Callable, TypedDict

from langgraph.graph import END, START, StateGraph
from langchain_core.runnables import RunnableConfig

from . import logbus
from .llm import FatalApiError, StageSkipped
from .models import (
    Assessment, Bom, Brief, Cad, Design, Guide, Learning, PriorArt, Scene, SceneAssets, StageStatus,
)
from .nodes import NodeCtx, assess, cad, design, guide, intake, learn, models, research, scene, source_parts


def merge_dicts(a: dict | None, b: dict | None) -> dict:
    return {**(a or {}), **(b or {})}


class ForgeState(TypedDict, total=False):
    prompt: str
    brief: Brief
    prior_art: PriorArt
    design: Design
    bom: Bom
    learning: Learning
    scene: Scene
    models: SceneAssets
    cad: Cad
    assessment: Assessment
    guide: Guide
    stages: Annotated[dict[str, StageStatus], merge_dicts]


# stage -> state keys that must exist for it to run
REQUIRES: dict[str, list[str]] = {
    "intake": [], "research": ["brief"], "design": ["brief"], "source_parts": ["design"],
    "learn": ["design"], "scene": ["design"], "models": ["scene"], "cad": ["scene"], "assess": ["design"], "guide": ["design"],
}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def stage_node(name: str, fn: Callable[[dict, NodeCtx], Awaitable[dict]], requires: list[str]):
    async def node(state: ForgeState, config: RunnableConfig) -> dict:
        ctx: NodeCtx = config["configurable"]["ctx"]
        if name in ctx.keep:  # finished in an earlier attempt: keep as is, emit nothing
            return {"stages": {}}
        attempt = ctx.attempts.get(name, 1)
        with logbus.use_stage(name) as usage:
            missing = [k for k in requires if state.get(k) is None]
            if missing:
                msg = f"needs {', '.join(missing)}"
                logbus.log("warn", f"skipped: {msg}")
                st = StageStatus(state="skipped", message=msg, finished_at=_now(), attempt=attempt)
                await ctx.emit(name, st)
                return {"stages": {name: st}}
            if ctx.fatal:
                msg = f"not run: {ctx.fatal}"
                logbus.log("warn", f"skipped: {msg}")
                st = StageStatus(state="skipped", message=msg, finished_at=_now(), attempt=attempt)
                await ctx.emit(name, st)
                return {"stages": {name: st}}
            started = _now()
            logbus.log("info", "started" if attempt == 1 else f"started (attempt {attempt})")
            await ctx.emit(name, StageStatus(state="running", started_at=started, attempt=attempt))
            out: dict[str, Any] = {}

            def status(state: str, message: str = "") -> StageStatus:
                return StageStatus(
                    state=state, message=message, started_at=started, finished_at=_now(),
                    usage=usage.model_copy(), attempt=attempt,
                )

            try:
                out = await fn(state, ctx)
                note = out.pop("_note", "")  # a done-with-message (e.g. CAD template fallback)
                err = next((getattr(v, "error", None) for v in out.values() if getattr(v, "error", None)), None)
                st = status("error", str(err)) if err else status("done", note)
            except StageSkipped as exc:
                out = {}
                st = status("skipped", str(exc))
            except Exception as exc:  # noqa: BLE001 - any failure isolates to this stage
                out = {}
                if isinstance(exc, FatalApiError):
                    ctx.fatal = ctx.fatal or str(exc)
                st = status("error", str(exc) or type(exc).__name__)
            secs = round((st.finished_at - started).total_seconds(), 1)
            if st.state == "done":
                logbus.log("info", f"done in {secs}s", duration_s=secs)
            elif st.state == "skipped":
                logbus.log("warn", f"skipped: {st.message}")
            else:
                logbus.log("error", f"error: {st.message}")
            await ctx.emit(name, st)
            return {**out, "stages": {name: st}}

    node.__name__ = name
    return node


_NODES = {
    "intake": intake, "research": research, "design": design, "source_parts": source_parts,
    "learn": learn, "scene": scene, "models": models, "cad": cad, "assess": assess, "guide": guide,
}
FAN_OUT = ["source_parts", "learn", "scene"]
JOIN = ["source_parts", "learn", "cad"]


def build_graph():
    g = StateGraph(ForgeState)
    for name, mod in _NODES.items():
        g.add_node(name, stage_node(name, mod.run, REQUIRES[name]))
    g.add_edge(START, "intake")
    g.add_edge("intake", "research")
    g.add_edge("research", "design")
    for n in FAN_OUT:
        g.add_edge("design", n)
    g.add_edge("scene", "models")  # resolve real CAD models for the parts
    g.add_edge("models", "cad")  # CAD needs the scene's enclosure spec and the fitted part sizes
    g.add_edge(JOIN, "assess")  # join: waits for source_parts, learn and cad
    g.add_edge("assess", "guide")
    g.add_edge("guide", END)
    return g.compile()
