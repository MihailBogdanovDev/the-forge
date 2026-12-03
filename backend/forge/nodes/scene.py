from ..models import Scene
from ._common import build_prompt


async def run(state, ctx) -> dict:
    system, prompt = build_prompt("scene", state, ctx.inventory)
    scene = await ctx.llm.structured(stage="scene", system=system, prompt=prompt, schema=Scene, effort="medium")
    return {"scene": scene}
