"""Explore, fight, collect, equip and manage supplies. Run python -m bridge.survival --show."""

from copy import copy

from .combat import CombatController, distance, main
from .strategy import Option, Reserves, equipment_options, resource_options, select


class SurvivalController:
    def __init__(self, reserves=Reserves(), selector=select):
        self.combat = CombatController()
        self.reserves = reserves
        self.selector = selector

    def choose(self, data, floor):
        if data["phase"] != "ready" or data.get("outcome") == "blocked":
            return self.combat.choose(data, floor)
        obs = data["observation"]
        enabled = [a for a, ok in zip(data["candidates"], data["mask"], strict=True) if ok]
        threatened = any(e["kind"] == "enemy" for e in obs["entities"])
        # Do not charge a proposed retreat or hold against the budget if we drink instead.
        proposal = copy(self.combat)
        action, reason = proposal.choose(data, floor)
        if threatened and action is None and reason not in ("no_safe_route", "retreat_limit"):
            return None, reason
        options = list(resource_options(obs, enabled, self.reserves))
        if action:
            options.append(Option(action, reason, 60 if threatened else 0))
        if not threatened:
            options.extend(equipment_options(obs, enabled))
            options.extend(self.loot_options(obs, enabled, data, floor))
        if not options:
            return None, reason
        best = self.selector(obs, tuple(options))
        if best not in options or best.action not in enabled:
            raise ValueError("Selector returned an unavailable action")
        if not threatened or best.action == action:
            self.combat = proposal
        return best.action, best.reason

    def loot_options(self, obs, enabled, data, floor):
        for action in enabled:
            if action["id"] == "PICK_UP":
                yield Option(action, "collect", 15)

        here = tuple(obs["player"]["cell"])
        explorer = self.combat.explorer
        steps = explorer.legal_steps(data, floor)

        def urgency(point):
            need_food = obs["player"]["hunger"] == "starving" and floor.items[point].kind == "food"
            return not need_food, distance(here, point)

        for target in sorted(floor.items, key=urgency):
            kind = floor.items[target].kind
            tile = floor.tiles[target]
            if kind in ("other", "item") or not tile.walkable or tile.plant or tile.trap or tile.container:
                continue
            if kind == "dew" and not obs["inventory"]["dew_space"]:
                continue
            if kind not in ("gold", "key", "dew") and obs["inventory"]["free_slots"] <= 0:
                continue
            if distance(here, target) <= 1:
                continue
            step = explorer.planner.next_step(floor, here, steps, target=target)
            if step is not None:
                yield Option(steps[step], "seek_" + kind, 10)
                return


if __name__ == "__main__":
    main(SurvivalController(), __doc__)
