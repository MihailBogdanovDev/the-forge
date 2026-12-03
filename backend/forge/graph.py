"""LangGraph pipeline: intake -> research -> design -> {source_parts, learn, scene, cad} -> assess -> guide."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Annotated, Any, Awaitable, Callable, TypedDict

from langgraph.graph import END, START, StateGraph
from langchain_core.runnables import RunnableConfig

from .llm import StageSkipped
from .models import (
    Assessment, Bom, Brief, Cad, Design, Guide, Learning, PriorArt, Scene, StageStatus,
)
from .nodes import NodeCtx, assess, cad, design, guide, intake, learn, research, scene, source_parts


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
    cad: Cad
    assessment: Assessment
    guide: Guide
    stages: Annotated[dict[str, StageStatus], merge_dicts]


# stage -> state keys that must exist for it to run
REQUIRES: dict[str, list[str]] = {
    "intake": [], "research": ["brief"], "design": ["brief"], "source_parts": ["design"],
    "learn": ["design"], "scene": ["design"], "cad": ["design"], "assess": ["design"], "guide": ["design"],
}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def stage_node(name: str, fn: Callable[[dict, NodeCtx], Awaitable[dict]], requires: list[str]):
    async def node(state: ForgeState, config: RunnableConfig) -> dict:
        ctx: NodeCtx = config["configurable"]["ctx"]
        missing = [k for k in requires if state.get(k) is None]
        if missing:
            st = StageStatus(state="skipped", message=f"needs {', '.join(missing)}", finished_at=_now())
            await ctx.emit(name, st)
            return {"stages": {name: st}}
        started = _now()
        await ctx.emit(name, StageStatus(state="running", started_at=started))
        out: dict[str, Any] = {}
        try:
            out = await fn(state, ctx)
            err = next((getattr(v, "error", None) for v in out.values() if getattr(v, "error", None)), None)
            st = (
                StageStatus(state="error", message=str(err), started_at=started, finished_at=_now())
                if err else StageStatus(state="done", started_at=started, finished_at=_now())
            )
        except StageSkipped as exc:
            out = {}
            st = StageStatus(state="skipped", message=str(exc), started_at=started, finished_at=_now())
        except Exception as exc:  # noqa: BLE001 - any failure isolates to this stage
            out = {}
            st = StageStatus(state="error", message=str(exc) or type(exc).__name__, started_at=started, finished_at=_now())
        await ctx.emit(name, st)
        return {**out, "stages": {name: st}}

    node.__name__ = name
    return node


_NODES = {
    "intake": intake, "research": research, "design": design, "source_parts": source_parts,
    "learn": learn, "scene": scene, "cad": cad, "assess": assess, "guide": guide,
}
FAN_OUT = ["source_parts", "learn", "scene", "cad"]


def build_graph():
    g = StateGraph(ForgeState)
    for name, mod in _NODES.items():
        g.add_node(name, stage_node(name, mod.run, REQUIRES[name]))
    g.add_edge(START, "intake")
    g.add_edge("intake", "research")
    g.add_edge("research", "design")
    for n in FAN_OUT:
        g.add_edge("design", n)
    g.add_edge(FAN_OUT, "assess")  # join: waits for all four
    g.add_edge("assess", "guide")
    g.add_edge("guide", END)
    return g.compile()
