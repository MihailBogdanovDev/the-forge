from datetime import date

from ..models import Bom
from ..prompts import SYSTEM_SOURCE_PARTS, SYSTEM_SOURCE_PARTS_EXTRACT
from ._common import build_prompt, matches_inventory


async def run(state, ctx) -> dict:
    _, prompt = build_prompt("source_parts", state, ctx.inventory)
    notes = await ctx.llm.research(stage="source_parts", system=SYSTEM_SOURCE_PARTS, prompt=prompt, max_searches=8)
    bom = await ctx.llm.structured(
        stage="source_parts", system=SYSTEM_SOURCE_PARTS_EXTRACT,
        prompt=f"{prompt}\n\n# Pricing notes\n{notes}", schema=Bom, effort="medium", step="extract",
    )
    owned_ids = {c.id for c in state["design"].components if c.owned or matches_inventory(c.name, ctx.inventory)}
    total = total_free = 0.0
    for item in bom.items:
        item.owned = item.owned or item.component_id in owned_ids or matches_inventory(item.name, ctx.inventory)
        cost = (item.unit_price or 0.0) * item.qty
        total += cost
        if not item.owned:
            total_free += cost
    bom.total_estimate = round(total, 2)
    bom.total_excluding_owned = round(total_free, 2)
    if not bom.priced_on:
        bom.priced_on = date.today().isoformat()
    return {"bom": bom}
