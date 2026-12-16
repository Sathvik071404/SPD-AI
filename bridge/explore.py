"""Explore floor 1 with a real Rogue, stopping at the first visible enemy."""

import argparse
from collections import deque
import time

from .client import GAME, GameClient


def neighbors(cell):
    x, y = cell
    for dx, dy in ((0, -1), (1, 0), (0, 1), (-1, 0),
                   (1, -1), (1, 1), (-1, 1), (-1, -1)):
        yield x + dx, y + dy


class Explorer:
    def __init__(self):
        self.visited = set()
        self.objects = set()

    def choose(self, data):
        """Return one currently enabled step or a reason to stop."""
        if data["phase"] != "ready":
            return None, data["phase"]
        obs = data["observation"]
        if any(e["kind"] == "enemy" for e in obs["entities"]):
            return None, "enemy_visible"
        if data.get("outcome") == "blocked":
            return None, "blocked"

        here = tuple(obs["player"]["cell"])
        self.visited.add(here)
        tiles = {tuple(t["cell"]): t for t in obs["cells"]}
        for cell, tile in tiles.items():
            if tile["visible"]:
                if any(k in tile for k in ("container", "item", "plant")):
                    self.objects.add(cell)
                else:
                    self.objects.discard(cell)
        occupied = {tuple(e["cell"]) for e in obs["entities"]}
        steps = {tuple(a["params"]["cell"]): a
                 for a, ok in zip(data["candidates"], data["mask"], strict=True)
                 if ok and a["id"] in ("MOVE", "OPEN_DOOR")}
        if not steps:
            return None, "no_step"

        # Breadth-first search over known terrain. Carry the first action of each
        # route so a later step can never be issued against a stale observation.
        queue = deque([(here, None)])
        seen = {here}
        while queue:
            cell, first = queue.popleft()
            if cell not in self.visited and (tiles[cell]["terrain"] == "door"
                                             or any(n not in tiles for n in neighbors(cell))):
                return first, None
            for nxt in neighbors(cell):
                if nxt in seen or nxt in self.objects or nxt in occupied:
                    continue
                if nxt not in tiles or not tiles[nxt]["walkable"]:
                    continue
                if cell == here and nxt not in steps:
                    continue
                seen.add(nxt)
                queue.append((nxt, first or steps[nxt]))
        return None, "no_reachable_frontier"


def explore(game, max_steps=80, *, show=False, log=print):
    planner = Explorer()
    data = game.reset_game()
    initial = len(data["observation"]["cells"])
    log(f"Rogue on floor 1 at [0, 0] with {initial} known cells")
    if show:
        time.sleep(1.5)
    moves = doors = 0
    while True:
        action, reason = planner.choose(data)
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
            log(f'{moves:3}  {action["id"]:9} {obs["player"]["cell"]}  '
                f'tick {obs["elapsed_ticks"]}  known {len(obs["cells"])}  '
                f'HP {obs["player"]["hp"]}')
        if show:
            time.sleep(0.28)
    obs = data["observation"]
    log(f"Stopped ({reason})  steps {moves}  doors opened {doors}")
    if obs:
        log(f'Known cells  {initial} -> {len(obs["cells"])}')
        for e in obs["entities"]:
            if e["kind"] == "enemy":
                log(f'Visible enemy  {e["label"]} at {e["cell"]}')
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
    with GameClient(game=args.game, show=args.show) as game:
        explore(game, args.max_steps, show=args.show, log=lambda line: print(line, flush=True))


if __name__ == "__main__":
    main()
