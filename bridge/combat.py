"""Optional floor-one combat baseline. Run with python -m bridge.combat --show."""

import argparse
from dataclasses import dataclass
import time

from .client import GAME, BridgeError, GameClient
from .explore import Explorer, neighbors


@dataclass(frozen=True)
class Tactics:
    retreat_hp: float = 0.35
    cautious_hp: float = 0.60
    narrow_sight: int = 3
    wait_limit: int = 1
    retreat_limit: int = 4
    encounter_limit: int = 30


def distance(a, b):
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))


class CombatController:
    """Choose one advertised input. A None input is a deliberate stop."""

    def __init__(self, tactics=Tactics()):
        self.tactics = tactics
        self.explorer = Explorer()
        self.waits = self.retreats = self.turns = 0

    def choose(self, data, floor):
        if data["phase"] != "ready":
            return None, data["phase"]
        if data.get("outcome") == "blocked":
            return None, "blocked"
        obs = data["observation"]
        player = obs["player"]
        here = tuple(player["cell"])
        enemies = [e for e in obs["entities"] if e["kind"] == "enemy"]
        if not enemies:
            self.turns = self.waits = self.retreats = 0
            action, reason = self.explorer.choose(data, floor)
            return action, reason or "explore"
        if any(e["type"] not in ("rat", "snake") for e in enemies):
            return None, "unsupported_enemy"
        if any(tuple(e["cell"]) not in floor.visible or e["observed_at"] != obs["elapsed_ticks"]
               or not e["handle"].startswith(f'r{obs["revision"]}_') for e in enemies):
            return None, "stale_observation"

        cfg = self.tactics
        if self.turns >= cfg.encounter_limit:
            return None, "encounter_limit"
        self.turns += 1
        steps = self.explorer.legal_steps(data, floor)
        enabled = [a for a, ok in zip(data["candidates"], data["mask"], strict=True) if ok]
        attacks = {(a["params"]["entity"], tuple(a["params"]["cell"])): a
                   for a in enabled if a["id"] == "ATTACK"}
        # Prefer a visibly wounded adjacent opponent. Break ties in favor of rats
        # since repeated direct attacks against a sewer snake can be costly.
        enemies.sort(key=lambda e: (distance(here, e["cell"]), e.get("health_bar", 4),
                                    e["type"] == "snake"))
        target = enemies[0]["cell"]
        close = distance(here, target)
        attack = None
        for enemy in enemies:
            if distance(here, enemy["cell"]) == 1:
                attack = attacks.get((enemy["handle"], tuple(enemy["cell"])))
                if attack:
                    break

        def safety(cell):
            gaps = [distance(cell, e["cell"]) for e in enemies]
            hazards = sum(1 for n in neighbors(cell) if n in floor.tiles and
                          floor.tiles[n].terrain in ("trap", "chasm"))
            return min(gaps), -gaps.count(1), -hazards, cell in floor.visited

        hp = (player["hp"] + player["shield"]) / player["max_hp"]
        cautious = len(enemies) > 1 or obs["vision"]["view_distance"] <= cfg.narrow_sight
        danger = hp <= cfg.retreat_hp or (cautious and hp <= cfg.cautious_hp)
        if danger or (close == 1 and not attack):
            best = max(steps, key=safety, default=None)
            if best is not None and safety(best)[:2] > safety(here)[:2]:
                if self.retreats >= cfg.retreat_limit:
                    return None, "retreat_limit"
                self.retreats += 1
                return steps[best], "retreat" if danger else "reposition"
            if not attack:
                return None, "no_safe_route"
        if attack:
            return attack, "attack"

        # Give an approaching opponent one opportunity to enter melee range.
        wait = next((a for a in enabled if a["id"] == "WAIT"), None)
        if wait and close == 2 and self.waits < cfg.wait_limit:
            self.waits += 1
            return wait, "hold"
        # Never deliberately step between two melee opponents.
        safe = {p: a for p, a in steps.items() if safety(p)[1] >= -1}
        nxt = self.explorer.planner.next_step(floor, here, safe, target=tuple(target))
        if nxt is not None:
            return safe[nxt], "approach"
        best = max(steps, key=safety, default=None)
        if best is not None and safety(best)[:3] > safety(here)[:3]:
            return steps[best], "reposition"
        return None, "no_safe_route"


def describe(data):
    if data["phase"] != "ready":
        return data["phase"]
    obs = data["observation"]
    player = obs["player"]
    foes = " ".join(f'{e["label"]}@{e["cell"]} bar {e.get("health_bar", "?")}/4'
                    for e in obs["entities"] if e["kind"] == "enemy")
    return (f'tick {obs["elapsed_ticks"]}  {player["cell"]}  HP {player["hp"]}/{player["max_hp"]} '
            f'shield {player["shield"]}  XP {player["xp"]}  {foes}').rstrip()


def play(game, max_actions, *, show=False, log=print, controller=None):
    controller = controller or CombatController()
    data = game.reset_game()
    log("Rogue  " + describe(data))
    if show:
        time.sleep(1.5)
    for number in range(1, max_actions + 1):
        action, decision = controller.choose(data, game.memory.current)
        if action is None:
            return decision
        data = game.perform_action(action)
        result = "  DEFEATED" if data.get("defeated") else ""
        if "pickup" in data:
            result = f'  {data["pickup"]}'
        if "consumption" in data:
            result = f'  {data["consumption"]}  hunger {data["observation"]["player"]["hunger"]}'
        log(f'{number:3}  {decision}  {action["id"]} {action["params"]}  {describe(data)}{result}')
        if data["phase"] != "ready":
            return data["phase"]
        if data.get("outcome") == "blocked":
            return "blocked"
        if show:
            time.sleep(0.35)
    return "action_limit"


def main(controller=None, description=__doc__):
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("--game", default=GAME)
    parser.add_argument("--show", action="store_true")
    parser.add_argument("--max-actions", type=int, default=80)
    args = parser.parse_args()
    if args.max_actions < 1:
        parser.error("--max-actions must be positive")
    with GameClient(game=args.game, show=args.show, local_only=True) as game:
        try:
            stop = play(game, args.max_actions, controller=controller, show=args.show, log=lambda s: print(s, flush=True))
        except BridgeError as error:
            if error.code != "unsupported_prompt":
                raise
            stop = error.code
        print(f"Stopped ({stop})")
        if args.show and stop != "unsupported_prompt":
            time.sleep(4)


if __name__ == "__main__":
    main()
