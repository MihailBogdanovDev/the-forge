from ..models import Brief
from ._common import build_prompt


async def run(state, ctx) -> dict:
    system, prompt = build_prompt("intake", state, ctx.inventory)
    brief = await ctx.llm.structured(stage="intake", system=system, prompt=prompt, schema=Brief, effort="medium")
    return {"brief": brief}
