from ..models import Guide
from ._common import build_prompt


async def run(state, ctx) -> dict:
    system, prompt = build_prompt("guide", state, ctx.inventory)
    g = await ctx.llm.structured(stage="guide", system=system, prompt=prompt, schema=Guide, effort="high")
    return {"guide": g}
