"""Deterministic decision tests with synthetic public snapshots."""

import unittest

from bridge.combat import CombatController, Tactics, distance
from bridge.memory import SpatialMemory
from test_explore import snapshot


def fight(*points, hp=20, shield=0, sight=8):
    data = snapshot((0, 0), {(x, y): "floor" for x in range(-3, 4) for y in range(-2, 3)},
                    masked=points)
    obs = data["observation"]
    obs["revision"] = 3
    obs["vision"]["view_distance"] = sight
    obs["player"].update(hp=hp, max_hp=20, shield=shield)
    for i, point in enumerate(points):
        handle = f"r3_{i}"
        obs["entities"].append({"kind": "enemy", "type": "rat", "cell": list(point),
                                "label": "rat", "handle": handle, "health_bar": 4,
                                "observed_at": 0})
        data["candidates"].append({"id": "ATTACK", "params": {"entity": handle, "cell": list(point)}})
        data["mask"].append(distance((0, 0), point) == 1)
    return data


class CombatTest(unittest.TestCase):
    def setUp(self):
        self.brain = CombatController()
        self.memory = SpatialMemory()

    def choose(self, data):
        floor = self.memory.observe("test", data["observation"])
        action, reason = self.brain.choose(data, floor)
        if action:
            self.assertTrue(data["mask"][data["candidates"].index(action)])
        return action, reason

    def test_attack_wounded_then_prefer_rat(self):
        data = fight((1, 1), (1, 0))
        enemies = data["observation"]["entities"]
        enemies[1].update(type="snake", health_bar=1)
        self.assertEqual(self.choose(data)[0]["params"]["entity"], "r3_1")
        enemies[1]["health_bar"] = 4
        self.assertEqual(self.choose(data)[0]["params"]["entity"], "r3_0")
        data["mask"][-2] = False
        self.assertEqual(self.choose(data)[0]["params"]["entity"], "r3_1")

    def test_range_and_bounded_hold(self):
        data = fight((2, 0))
        data["mask"][-1] = True  # Independent distance check even on a malformed mask.
        self.assertEqual(self.choose(data)[0]["id"], "WAIT")
        action, reason = self.choose(data)
        self.assertEqual((action["id"], reason), ("MOVE", "approach"))
        self.assertEqual(distance(action["params"]["cell"], (2, 0)), 1)
        self.assertEqual(self.choose(fight((3, 0)))[1], "approach")

    def test_retreat_risk_and_shield(self):
        self.assertEqual(self.choose(fight((1, 0), hp=5))[1], "retreat")
        self.assertEqual(self.choose(fight((1, 0), hp=5, shield=7))[1], "attack")
        self.assertEqual(self.choose(fight((1, 0), hp=10, sight=2))[1], "retreat")
        self.assertEqual(self.choose(fight((1, 0), (1, 1), hp=10))[1], "retreat")
        self.brain = CombatController(Tactics(retreat_limit=0))
        self.assertEqual(self.choose(fight((1, 0), hp=1)), (None, "retreat_limit"))

    def test_reposition_and_hazards(self):
        data = fight((1, 0))
        data["mask"][-1] = False
        next(t for t in data["observation"]["cells"] if t["cell"] == [-1, -1]).update(
            terrain="trap", trap="dart", walkable=False)
        action, reason = self.choose(data)
        self.assertEqual(reason, "reposition")
        self.assertEqual(action["params"]["cell"], [-1, 1])
        data["mask"][1:] = [False] * (len(data["mask"]) - 1)
        self.assertEqual(self.choose(data), (None, "no_safe_route"))

    def test_stale_hidden_and_unsupported(self):
        data = fight((1, 0))
        enemy = data["observation"]["entities"][0]
        enemy["handle"] = "r2_0"
        self.assertEqual(self.choose(data), (None, "stale_observation"))
        enemy.update(handle="r3_0", observed_at=-1)
        self.assertEqual(self.choose(data), (None, "stale_observation"))
        enemy.update(observed_at=0, type="other")
        self.assertEqual(self.choose(data), (None, "unsupported_enemy"))
        enemy.update(type="rat", cell=[10, 10])
        self.assertEqual(self.choose(data), (None, "stale_observation"))

    def test_resume_and_terminal(self):
        self.assertEqual(self.choose(fight((1, 0)))[1], "attack")
        clear = fight()
        clear["defeated"] = True
        self.assertEqual(self.choose(clear)[1], "explore")
        self.assertFalse(self.memory.current.entities)
        self.assertEqual(self.brain.choose({"phase": "terminal"}, None), (None, "terminal"))
        self.assertEqual(self.choose(clear | {"outcome": "blocked"}), (None, "blocked"))
        self.brain = CombatController(Tactics(encounter_limit=1))
        self.choose(fight((1, 0)))
        self.assertEqual(self.choose(fight((1, 0))), (None, "encounter_limit"))
