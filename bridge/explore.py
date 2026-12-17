"""Explore floor 1 with a real Rogue, stopping at the first visible enemy."""

import argparse
from collections import deque
import time

from .client import GAME, GameClient
from .memory import SpatialMemory


def neighbors(cell):
    x, y = cell
    for dx, dy in ((0, -1), (1, 0), (0, 1), (-1, 0),
                   (1, -1), (1, 1), (-1, 1), (-1, -1)):
        yield x + dx, y + dy


class StrategicPlanner:
    """Find a shortest route to a frontier or staging cell beside a known objective."""

    def next_step(self, floor, here, enabled, objective=None, *, target=None):
        targets = {target} if target is not None else (floor.objectives(objective) if objective else None)
        queue = deque([(here, None)])
        seen = {here}
        while queue:
            cell, first = queue.popleft()
            if targets is not None:
                if any(n in targets for n in neighbors(cell)):
                    return first
            elif cell not in floor.visited:
                if floor.tiles[cell].terrain == "door" or any(n not in floor.tiles for n in neighbors(cell)):
                    return first
            for nxt in neighbors(cell):
                if nxt in seen or not floor.traversable(nxt):
                    continue
                if cell == here and nxt not in enabled:
                    continue
                seen.add(nxt)
                queue.append((nxt, first or nxt))
        return None


class Explorer:
    """Tactical controller for one run. Consume one fresh snapshot per decision."""

    def __init__(self):
        self.memory = SpatialMemory()
        self.planner = StrategicPlanner()

    def choose(self, data, floor=None):
        if data["phase"] != "ready":
            return None, data["phase"]
        obs = data["observation"]
        if floor is None:  # Standalone observations, e.g. replay or simulation.
            floor = self.memory.observe(data.get("episode"), obs)
        if any(e["kind"] == "enemy" for e in obs["entities"]):
            return None, "enemy_visible"
        if data.get("outcome") == "blocked":
            return None, "blocked"

        steps = self.legal_steps(data, floor)
        if not steps:
            return None, "no_step"
        here = tuple(obs["player"]["cell"])
        target = self.planner.next_step(floor, here, steps)
        if target is None:
            return None, "no_reachable_frontier"
        return steps[target], None

    @staticmethod
    def legal_steps(data, floor):
        steps = {}
        for action, ok in zip(data["candidates"], data["mask"], strict=True):
            if ok and action["id"] in ("MOVE", "OPEN_DOOR"):
                target = tuple(action["params"]["cell"])
                if target in floor.visible and floor.traversable(target):
                    steps[target] = action
        return steps


def explore(game, max_steps=80, *, show=False, log=print):
    planner = Explorer()
    data = game.reset_game()
    memory = getattr(game, "memory", None)
    obs = data["observation"]
    initial = len(obs["cells"])
    log(f'Rogue on floor {obs["player"]["floor"]} at {obs["player"]["cell"]} with {initial} known cells')
    if show:
        time.sleep(1.5)
    moves = doors = 0
    while True:
        action, reason = planner.choose(data, memory.current if memory else None)
        if reason:
            break
        if moves >= max_steps:
            reason = "step_limit"
            break
        data = game.perform_action(action)
        if data["outcome"] == "applied":
            moves += 1
            doors += int(action["id"] == "OPEN_DOOR")
        obs = data["observation"]
        if obs:
            known = len(memory.current.tiles) if memory else len(obs["cells"])
            visible = sum(t["visible"] for t in obs["cells"])
            log(f'{moves:3}  {action["id"]:9} {obs["player"]["cell"]}  '
                f'tick {obs["elapsed_ticks"]}  sight {obs["vision"]["view_distance"]}  '
                f'visible {visible}  known {known}  '
                f'HP {obs["player"]["hp"]}')
        if show:
            time.sleep(0.28)
    obs = data["observation"]
    log(f"Stopped ({reason})  steps {moves}  doors opened {doors}")
    if obs:
        final = len(memory.current.tiles) if memory else len(obs["cells"])
        log(f'Known cells  {initial} -> {final}')
        for e in obs["entities"]:
            if e["kind"] == "enemy":
                log(f'Visible enemy  {e["label"]} at {e["cell"]}  distance {e["distance"]}  '
                    f'bar {e.get("health_bar", "?")}/4  effects {e.get("effects", [])}')
    if show:
        time.sleep(4)
    return reason, moves, data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", default=GAME, help="Windows 4.0.3 package directory")
    parser.add_argument("--show", action="store_true", help="Watch the Rogue walk in the game window")
    parser.add_argument("--max-steps", type=int, default=80)
    args = parser.parse_args()
    if args.max_steps < 1:
        parser.error("--max-steps must be positive")
    with GameClient(game=args.game, show=args.show, local_only=True) as game:
        explore(game, args.max_steps, show=args.show, log=lambda line: print(line, flush=True))


if __name__ == "__main__":
    main()
