"""Tactical preferences. Scores are priorities, never shop prices or hidden game facts."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Option:
    action: dict
    reason: str
    priority: int


def gear_value(item, player):
    """Compare only within a slot. Unknowns are candidates for identification."""
    if item.get("known_curse") is True:
        return "avoid", 0
    if not item["identified"] or item.get("known_curse") is None:
        return "identify", 0
    if item.get("strength", 0) > player["strength"]:
        return "store", 0
    if item["category"] == "ring":
        # A non-negative identified ring can occupy a free slot without removing the cloak.
        return "wear", 1 if item["known_level"] >= 0 else 0
    bounds = item["damage"] if item["category"] == "weapon" else item["absorption"]
    return "wear", sum(bounds)


def equipment_options(obs, enabled):
    player = obs["player"]
    items = {i["handle"]: i for i in obs["inventory"]["items"]}
    worn = {i["slot"]: i for i in items.values() if i["slot"] != "bag"}
    for action in enabled:
        params = action["params"]
        if action["id"] == "IDENTIFY":
            target = items[params["target"]]
            if gear_value(target, player)[0] == "identify" and target.get("strength", 0) <= player["strength"]:
                yield Option(action, "identify_" + target["category"], 25)
        elif action["id"] == "EQUIP":
            item = items[params["item"]]
            category = item["category"]
            current = worn.get(category)
            baseline = gear_value(current, player)[1] if current and category != "ring" else 0
            reason, score = gear_value(item, player)
            if reason == "wear" and score > baseline:
                yield Option(action, "improve_" + category, 30)
