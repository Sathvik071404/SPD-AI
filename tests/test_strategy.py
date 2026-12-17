import unittest

from bridge.strategy import equipment_options, gear_value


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
