import unittest

from bridge.memory import SpatialMemory
from bridge.strategy import Option, equipment_options, gear_value
from bridge.survival import SurvivalController
from test_combat import fight


class StrategyTest(unittest.TestCase):
    def setUp(self):
        self.player = {"strength": 10}
        self.dagger = {"category": "weapon", "slot": "weapon", "handle": "i1_0", "strength": 10,
                       "damage": [1, 8], "known_curse": False, "identified": True}
        self.spare = self.dagger | {"slot": "bag", "handle": "i1_1"}
        self.obs = {"player": self.player, "inventory": {"items": [self.dagger, self.spare]}}
        self.equip = {"id": "EQUIP", "params": {"item": "i1_1"}}

    def test_unknown_unsafe_heavy_and_rings(self):
        for change, reason in (({"known_curse": None, "identified": False}, "identify"),
                               ({"known_curse": True}, "avoid"), ({"strength": 11}, "store")):
            self.assertEqual(gear_value(self.spare | change, self.player), (reason, 0))
        ring = {"category": "ring", "known_curse": False, "identified": True, "known_level": 0}
        self.assertEqual(gear_value(ring, self.player), ("wear", 1))
        self.assertEqual(gear_value(ring | {"known_level": -1}, self.player)[1], 0)

    def test_only_enabled_strict_improvements(self):
        self.assertFalse(list(equipment_options(self.obs, [self.equip])))
        self.spare["damage"] = [2, 10]
        self.assertFalse(list(equipment_options(self.obs, [])))
        self.assertEqual(next(equipment_options(self.obs, [self.equip])).action, self.equip)
        self.spare.update(identified=False, known_curse=None)
        identify = {"id": "IDENTIFY", "params": {"target": "i1_1", "item": "i1_2"}}
        self.assertEqual(next(equipment_options(self.obs, [identify])).action, identify)
        self.spare["strength"] = 14
        self.assertFalse(list(equipment_options(self.obs, [identify])))


class ResourceTest(unittest.TestCase):
    def scenario(self, *uses, hp=20, hunger="normal", enemy=False):
        data = fight((1, 0), hp=hp) if enemy else fight(hp=hp)
        obs = data["observation"]
        obs["player"].update(healing=False, hunger=hunger)
        items = []
        for use in uses:
            handle = f"i3_{len(items)}"
            kind = {"ration": "food", "pasty": "food", "dew": "waterskin"}.get(use, "potion")
            items.append(dict(slot="bag", handle=handle, identified=True, use=use, category=kind))
            data["candidates"].append({"id": "USE_ITEM", "params": {
                "item": handle, "verb": "EAT" if kind == "food" else "DRINK"}})
            data["mask"].append(True)
        obs["inventory"] = {"items": items, "free_slots": 5, "dew_space": 19}
        self.floor = SpatialMemory().observe("one", obs)
        self.brain = SurvivalController()
        return data

    def test_conservation_and_danger(self):
        data = self.scenario("ration", hunger="hungry")
        self.assertEqual(self.brain.choose(data, self.floor)[1], "explore")
        data["observation"]["player"]["hunger"] = "starving"
        self.assertEqual(self.brain.choose(data, self.floor)[1], "eat")
        data = self.scenario("ration", "dew", "healing", hp=5, hunger="starving", enemy=True)
        self.assertEqual(self.brain.choose(data, self.floor)[1], "emergency_healing")
        self.assertEqual(self.brain.combat.retreats, 0)
        data["observation"]["player"]["healing"] = True
        self.assertEqual(self.brain.choose(data, self.floor)[1], "retreat")

    def test_dew_mask_and_unknown_identity(self):
        data = self.scenario("dew", "healing", hp=11)
        self.assertEqual(self.brain.choose(data, self.floor)[1], "recover_dew")
        data["mask"][-2] = False
        self.assertEqual(self.brain.choose(data, self.floor)[1], "explore")
        data["observation"]["player"]["hp"] = 3
        data["observation"]["inventory"]["items"][-1]["identified"] = False
        self.assertEqual(self.brain.choose(data, self.floor)[1], "explore")

    def test_interruption_and_selector_boundary(self):
        data = self.scenario("ration", enemy=True)
        data["outcome"] = "interrupted"
        self.assertEqual(self.brain.choose(data, self.floor)[1], "attack")
        self.brain.selector = lambda obs, options: Option({"id": "FAKE"}, "invalid", 999)
        with self.assertRaises(ValueError):
            self.brain.choose(data, self.floor)
