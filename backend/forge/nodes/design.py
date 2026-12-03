from ..models import Design
from ._common import build_prompt, matches_inventory


async def run(state, ctx) -> dict:
    system, prompt = build_prompt("design", state, ctx.inventory)
    design = await ctx.llm.structured(stage="design", system=system, prompt=prompt, schema=Design, effort="high")
    for c in design.components:
        if matches_inventory(c.name, ctx.inventory):
            c.owned = True
    return {"design": design}
