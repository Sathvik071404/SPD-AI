"""Feed the same controller public windows of changing dimensions and range."""

import unittest

from bridge.explore import Explorer, StrategicPlanner
from bridge.memory import SpatialMemory
from test_explore import snapshot


def window(here, tiles, *, depth=1, branch=0, tick=0, radius=8, run="A"):
    x, y = here
    local = {p: t for p, t in tiles.items() if max(abs(x-p[0]), abs(y-p[1])) <= radius}
    data = snapshot(here, local)
    data["episode"] = run
    obs = data["observation"]
    obs["player"]["floor"] = depth
    obs.update(branch=branch, elapsed_ticks=tick)
    obs["vision"].update(view_distance=radius, effects={}, torch_count=0)
    return data


class MemoryTest(unittest.TestCase):
    def test_separate_runs_branches_and_revisit(self):
        explorer = Explorer()
        start = {(0, 0): "floor", (-1, -1): "door"}
        explorer.choose(window((0, 0), start, depth=21))
        original = explorer.memory.current
        for key in ({"depth": 22}, {"depth": 21, "branch": 1}, {"depth": 21, "run": "B"}):
            explorer.choose(window((0, 0), {(0, 0): "water"}, **key))
            self.assertFalse(original.visible)
            self.assertEqual(explorer.memory.current.status((-1, -1)), "unknown")
        explorer.choose(window((10, 10), {(10, 10): "floor"}, depth=21, tick=50))
        self.assertIs(original, explorer.memory.current)
        self.assertEqual(len(explorer.memory.floors), 4)
        self.assertEqual(original.status((-1, -1)), "remembered")
        self.assertEqual(original.tiles[-1, -1].terrain, "door")
        self.assertEqual(original.visited, {(0, 0), (10, 10)})

    def test_vision_expiry_stale_reports_and_refresh(self):
        memory = SpatialMemory()
        tiles = {(0, 0): "floor", (-5, 0): "floor", (4, 0): "floor", (6, 0): "trap"}
        obs = window((0, 0), tiles, radius=2)["observation"]
        obs["vision"]["torch_count"] = 1
        floor = memory.observe("run", obs)
        self.assertEqual(floor.status((4, 0)), "unknown")
        lit = window((0, 0), tiles, radius=6, tick=1)["observation"]
        lit["vision"]["effects"]["light"] = 10
        lit["entities"] = [{"kind": "enemy", "label": "rat", "cell": [-5, 0]}]
        for t in lit["cells"]:
            if t["cell"] == [4, 0]:
                t.update(item="torch", item_kind="torch")
            elif t["terrain"] == "trap":
                t.update(trap="dart trap", walkable=False)
        memory.observe("run", lit)
        self.assertEqual(floor.status((-5, 0)), "visible")
        self.assertEqual(floor.items[4, 0].kind, "torch")
        dark = window((0, 0), tiles, radius=2, tick=11)["observation"]
        memory.observe("run", dark)
        self.assertEqual(floor.status((-5, 0)), "remembered")
        self.assertEqual(floor.entities[-5, 0].last_seen, 1)
        self.assertEqual(floor.items[4, 0].last_seen, 1)
        self.assertEqual(floor.tiles[6, 0].trap, "dart trap")
        self.assertEqual(floor.tiles[6, 0].last_seen, 1)
        self.assertEqual(floor.status((3, 2)), "unknown")
        self.assertTrue(floor.traversable((-5, 0)))  # No current enemy claim.
        self.assertFalse(floor.traversable((4, 0)))
        self.assertTrue(all("item" not in t and "trap" not in t for t in floor.remembered_cells()))
        tiles[6, 0] = "water"
        memory.observe("run", window((0, 0), tiles, tick=15)["observation"])
        self.assertFalse(floor.entities or floor.items)
        self.assertIsNone(floor.tiles[6, 0].trap)

    def test_changing_sight_and_rectangular_layouts(self):
        for width, height in ((43, 19), (27, 61), (140, 83)):
            explorer = Explorer()
            tiles = {(x, y): "floor" for x in range(-width//2, width//2)
                     for y in range(-height//2, height//2)}
            here = (0, 0)
            previous = set()
            for tick, radius in enumerate((8, 5, 4, 3, 2, 1, 6, 12, 2)):
                data = window(here, tiles, tick=tick, radius=radius)
                action, reason = explorer.choose(data)
                self.assertIsNone(reason)
                floor = explorer.memory.current
                self.assertLessEqual(previous, floor.tiles.keys())
                previous = set(floor.tiles)
                target = tuple(action["params"]["cell"])
                self.assertIn(target, floor.visible)
                self.assertEqual(max(abs(a-b) for a, b in zip(target, here)), 1)
                self.assertTrue(data["mask"][data["candidates"].index(action)])
                here = target
            self.assertGreater(len(floor.tiles), len(floor.visible))

    def test_large_connected_map_stairs_and_disconnected_coordinates(self):
        grid = {(x, y): "floor" for x in range(-130, 131) for y in range(-63, 65)}
        grid[130, 0] = "stairs_down"
        grid[-10**7, 10**7] = "door"
        obs = snapshot((-130, 0), grid)["observation"]
        floor = SpatialMemory().observe("run", obs)
        self.assertEqual(len(floor.tiles), 261*128 + 1)
        self.assertEqual(floor.objectives("stairs_down"), {(130, 0)})
        planner = StrategicPlanner()
        self.assertEqual(planner.next_step(floor, (-130, 0), {(-129, 0)}, "stairs_down"), (-129, 0))
        self.assertIsNone(planner.next_step(floor, (-130, 0), {(-129, 0)}, "door"))

    def test_replan_after_new_hazard_and_reject_unseen_step(self):
        explorer = Explorer()
        tiles = {(0, 0): "floor", (1, 0): "floor", (2, 0): "floor", (1, 1): "floor"}
        step, _ = explorer.choose(window((0, 0), tiles, radius=1))
        self.assertEqual(explorer.memory.current.status((2, 0)), "unknown")
        here = tuple(step["params"]["cell"])
        self.assertEqual(here, (1, 0))
        tiles[2, 0] = "trap"
        data = window(here, tiles, radius=1, tick=1)
        data["observation"]["cells"][2].update(trap="dart trap", walkable=False)
        step, _ = explorer.choose(data)
        self.assertEqual(step["params"]["cell"], [1, 1])
        # A remembered cell can never authorize the next step, even with a bad mask.
        data["observation"]["cells"] = [data["observation"]["cells"][1]]
        self.assertEqual(explorer.choose(data), (None, "no_step"))
