"""Explore, fight and collect public loot with a Rogue. Run python -m bridge.survival --show."""

from .combat import CombatController, distance, main


class SurvivalController:
    def __init__(self):
        self.combat = CombatController()

    def choose(self, data, floor):
        fallback = self.combat.choose(data, floor)
        if data["phase"] != "ready" or data.get("outcome") == "blocked":
            return fallback
        obs = data["observation"]
        if any(e["kind"] == "enemy" for e in obs["entities"]):
            return fallback

        for action, enabled in zip(data["candidates"], data["mask"], strict=True):
            if enabled and action["id"] == "PICK_UP":
                return action, "collect"

        here = tuple(obs["player"]["cell"])
        explorer = self.combat.explorer
        steps = explorer.legal_steps(data, floor)
        for target in sorted(floor.items, key=lambda p: distance(here, p)):
            kind = floor.items[target].kind
            tile = floor.tiles[target]
            if kind in ("other", "item") or not tile.walkable or tile.plant or tile.trap or tile.container:
                continue
            if kind not in ("gold", "key") and obs["inventory"]["free_slots"] <= 0:
                continue
            if distance(here, target) <= 1:
                continue
            step = explorer.planner.next_step(floor, here, steps, target=target)
            if step is not None:
                return steps[step], "seek_" + kind
        return fallback


if __name__ == "__main__":
    main(SurvivalController(), __doc__)
