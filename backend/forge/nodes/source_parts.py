from datetime import date

from .. import logbus
from ..models import Bom
from ..price_cache import PriceCache
from ..prompts import SYSTEM_SOURCE_PARTS, SYSTEM_SOURCE_PARTS_EXTRACT
from ._common import build_prompt, matches_inventory


async def run(state, ctx) -> dict:
    design = state["design"]
    cache = PriceCache(ctx.store.root)
    cached = {c.id: item for c in design.components if (item := cache.item_for(c)) is not None}
    missing = [c for c in design.components if c.id not in cached]
    logbus.log("info", f"prices: {len(cached)} reused from cache (≤7 days old), {len(missing)} searched")

    new_items = []
    currency = next((i.currency for i in cached.values()), "EUR")
    priced_on = ""
    if missing:
        sub = dict(state, design=design.model_copy(update={
            "components": missing,
            "connections": [x for x in design.connections
                            if x.from_component in {c.id for c in missing} or x.to_component in {c.id for c in missing}],
        })) if cached else state
        _, prompt = build_prompt("source_parts", sub, ctx.inventory)
        notes = await ctx.llm.research(stage="source_parts", system=SYSTEM_SOURCE_PARTS, prompt=prompt, max_searches=8)
        found = await ctx.llm.structured(
            stage="source_parts", system=SYSTEM_SOURCE_PARTS_EXTRACT,
            prompt=f"{prompt}\n\n# Pricing notes\n{notes}", schema=Bom, effort="medium", step="extract",
        )
        new_items, currency, priced_on = found.items, found.currency, found.priced_on
        by_id = {c.id: c for c in missing}
        cache.put_items([(by_id[i.component_id], i) for i in new_items if i.component_id in by_id])

    # Merge in design order; anything the model returned for unknown ids keeps its place at the end.
    fresh = {i.component_id: i for i in new_items}
    items = [cached.get(c.id) or fresh.pop(c.id) for c in design.components if c.id in cached or c.id in fresh]
    items += list(fresh.values())
    bom = Bom(currency=currency, items=items, priced_on=priced_on)

    owned_ids = {c.id for c in design.components if c.owned or matches_inventory(c.name, ctx.inventory)}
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
