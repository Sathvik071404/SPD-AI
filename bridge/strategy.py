"""Tactical preferences. Scores are priorities, never shop prices or hidden game facts."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Option:
    action: dict
    reason: str
    priority: int


@dataclass(frozen=True)
class Reserves:
    emergency_hp: float = 0.35
    recover_hp: float = 0.60


def resource_options(obs, enabled, reserves):
    player = obs["player"]
    hp = player["hp"] / player["max_hp"]
    threatened = any(e["kind"] == "enemy" for e in obs["entities"])
    items = {i["handle"]: i for i in obs["inventory"]["items"]}
    for action in enabled:
        if action["id"] != "USE_ITEM":
            continue
        item = items[action["params"]["item"]]
        if not item["identified"]:
            continue
        use = item.get("use")
        if use in ("healing", "dew") and not player["healing"]:
            if hp <= reserves.emergency_hp:
                # A single drop may be insufficient against an adjacent attacker.
                yield Option(action, "emergency_" + use, 100 if use == "healing" else 95)
            elif use == "dew" and hp <= reserves.recover_hp and not threatened:
                yield Option(action, "recover_dew", 70)
        if threatened:
            continue
        if use == "strength":
            yield Option(action, "gain_strength", 50)
        if item["category"] == "food":
            if player["hunger"] == "starving":
                yield Option(action, "eat", {"pasty": 83, "ration": 82, "small_ration": 81}[use])
            elif player["hunger"] == "hungry" and hp <= reserves.recover_hp and use != "pasty":
                yield Option(action, "eat_before_starvation", 65)


def select(observation, options):
    """Deterministic selector. A future learned policy can rank these same enabled options."""
    return max(options, key=lambda option: option.priority, default=None)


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
            if target["category"] == "potion":
                if not any(i.get("use") == "healing" for i in items.values()):
                    yield Option(action, "identify_potion", 20)
                continue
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
