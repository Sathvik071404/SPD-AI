import unittest

from bridge.explore import Explorer, explore, neighbors


def snapshot(here, floor, *, masked=(), enemy=False):
    cells = [{"cell": list(c), "walkable": True, "terrain": t, "visible": True}
             for c, t in floor.items()]
    actions = [{"id": "WAIT", "params": {}}]
    mask = [True]
    for c in neighbors(here):
        actions.append({"id": "OPEN_DOOR" if floor.get(c) == "door" else "MOVE",
                        "params": {"cell": list(c)}})
        mask.append(c in floor and c not in masked)
    entities = [{"kind": "enemy", "label": "rat", "cell": [2, 0], "distance": 1}] if enemy else []
    obs = {"player": {"cell": list(here), "hp": 20, "floor": 1}, "cells": cells,
           "branch": 0, "vision": {"view_distance": 8},
           "entities": entities, "elapsed_ticks": 0}
    return {"phase": "ready", "observation": obs, "mask": mask, "candidates": actions}


class ExplorationTest(unittest.TestCase):
    def test_route_across_visited_tiles_to_door(self):
        planner = Explorer()
        floor = {(0, 0): "floor", (1, 0): "floor", (2, 0): "floor", (3, 0): "door"}
        planner.memory.observe(None, snapshot((0, 0), floor)["observation"]).visited.update({(1, 0), (2, 0)})
        step, reason = planner.choose(snapshot((0, 0), floor))
        self.assertIsNone(reason)
        self.assertEqual(step, {"id": "MOVE", "params": {"cell": [1, 0]}})
        step, _ = planner.choose(snapshot((2, 0), floor))
        self.assertEqual(step, {"id": "OPEN_DOOR", "params": {"cell": [3, 0]}})
        planner.memory.current.visited.add((3, 0))
        self.assertEqual(planner.choose(snapshot((2, 0), floor)), (None, "no_reachable_frontier"))

    def test_mask_and_stop_conditions(self):
        floor = {(0, 0): "floor", (0, -1): "floor", (1, 1): "floor"}
        data = snapshot((0, 0), floor, masked=[(0, -1)])
        planner = Explorer()
        self.assertEqual(planner.choose(data)[0]["params"]["cell"], [1, 1])
        self.assertEqual(planner.choose(data | {"outcome": "blocked"}), (None, "blocked"))
        self.assertEqual(planner.choose({"phase": "terminal"}), (None, "terminal"))
        self.assertEqual(planner.choose(snapshot((0, 0), floor, masked=floor)), (None, "no_step"))

    def test_no_second_action_after_enemy_appears(self):
        floor = {(0, 0): "floor", (1, 0): "floor", (2, 0): "floor"}

        class Game:
            calls = 0

            def reset_game(self):
                return snapshot((0, 0), floor)

            def perform_action(self, action):
                self.calls += 1
                return snapshot((1, 0), floor, enemy=True) | {"outcome": "applied"}

        game = Game()
        reason, moves, _ = explore(game, log=lambda line: None)
        self.assertEqual((reason, moves, game.calls), ("enemy_visible", 1, 1))

    def test_remembered_loot_blocks_route_until_seen_clear(self):
        planner = Explorer()
        floor = {(0, 0): "floor", (1, 0): "floor", (2, 0): "floor", (3, 0): "door"}
        data = snapshot((0, 0), floor)
        planner.memory.observe(None, data["observation"]).visited.update({(1, 0), (2, 0)})
        tile = data["observation"]["cells"][2]
        tile["item"] = "gold"
        self.assertEqual(planner.choose(data), (None, "no_reachable_frontier"))
        del tile["item"]
        tile["visible"] = False
        self.assertEqual(planner.choose(data), (None, "no_reachable_frontier"))
        tile["visible"] = True
        self.assertEqual(planner.choose(data)[0]["params"]["cell"], [1, 0])
