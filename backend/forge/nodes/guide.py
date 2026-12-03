from .. import logbus
from ..models import Guide
from ._common import build_prompt


async def run(state, ctx) -> dict:
    system, prompt = build_prompt("guide", state, ctx.inventory)
    g = await ctx.llm.structured(stage="guide", system=system, prompt=prompt, schema=Guide, effort="high")
    scene = state.get("scene")
    if scene is not None:  # assembly_parts must name real scene parts
        ids = {p.id for p in scene.parts}
        for step in g.steps:
            bad = [i for i in step.assembly_parts if i not in ids]
            if bad:
                logbus.log("warn", f"guide step {step.n}: dropped unknown assembly_parts {bad}")
                step.assembly_parts = [i for i in step.assembly_parts if i in ids]
    return {"guide": g}
