from ..models import PriorArt
from ..prompts import SYSTEM_RESEARCH, SYSTEM_RESEARCH_EXTRACT
from ._common import build_prompt


async def run(state, ctx) -> dict:
    _, prompt = build_prompt("research", state, ctx.inventory)
    notes = await ctx.llm.research(stage="research", system=SYSTEM_RESEARCH, prompt=prompt, max_searches=6)
    art = await ctx.llm.structured(
        stage="research", system=SYSTEM_RESEARCH_EXTRACT,
        prompt=f"{prompt}\n\n# Research notes\n{notes}", schema=PriorArt, effort="medium", step="extract",
    )
    return {"prior_art": art}
