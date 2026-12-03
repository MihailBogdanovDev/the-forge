from __future__ import annotations

from ..models import Inventory
from ..prompts import SYSTEMS, user_prompt


def build_prompt(stage: str, state: dict, inventory: Inventory) -> tuple[str, str]:
    return SYSTEMS[stage], user_prompt(stage, state, inventory)


def matches_inventory(name: str, inventory: Inventory) -> bool:
    n = name.strip().lower()
    if not n:
        return False
    for item in inventory.items:
        i = item.name.strip().lower()
        if i and (i in n or n in i):
            return True
    return False
