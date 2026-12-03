from ..models import Assessment
from ._common import build_prompt


async def run(state, ctx) -> dict:
    system, prompt = build_prompt("assess", state, ctx.inventory)
    a = await ctx.llm.structured(stage="assess", system=system, prompt=prompt, schema=Assessment, effort="high")
    return {"assessment": a}
