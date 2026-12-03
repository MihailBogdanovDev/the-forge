from ..models import Learning
from ..prompts import SYSTEM_LEARN, SYSTEM_LEARN_EXTRACT
from ._common import build_prompt


async def run(state, ctx) -> dict:
    _, prompt = build_prompt("learn", state, ctx.inventory)
    notes = await ctx.llm.research(stage="learn", system=SYSTEM_LEARN, prompt=prompt, max_searches=5)
    learning = await ctx.llm.structured(
        stage="learn", system=SYSTEM_LEARN_EXTRACT,
        prompt=f"{prompt}\n\n# Research notes\n{notes}", schema=Learning, effort="medium", step="extract",
    )
    return {"learning": learning}
