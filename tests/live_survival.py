"""Disposable official Windows runs. No generated supplies, forced rolls or profile edits."""

import unittest

from bridge.client import BridgeError, GameClient
from bridge.survival import SurvivalController
from live_bridge import fingerprint


class SurvivalTest(unittest.TestCase):
    def setUp(self):
        original = fingerprint()
        self.addCleanup(lambda: self.assertEqual(original, fingerprint()))

    def test_equipment(self):
        with GameClient(local_only=True) as game:
            data = game.reset_game()
            start = data["observation"]
            for slot, stat, bounds in (("weapon", "damage", [1, 8]), ("armor", "absorption", [0, 2])):
                item = next(i for i in data["observation"]["inventory"]["items"] if i["slot"] == slot)
                self.assertEqual(item[stat], bounds)
                self.assertEqual(item["strength"], 10)
                self.assertIs(item["known_curse"], False)
                params = {"item": item["handle"]}
                data = game.perform_action({"id": "UNEQUIP", "params": params})
                self.assertIsNone(data["observation"]["player"][slot])
                with self.assertRaises(BridgeError) as error:
                    game.perform_action({"id": "EQUIP", "params": params})
                self.assertEqual(error.exception.code, "invalid_action")
                self.assertEqual(game.get_observation()["observation"], data["observation"])
                action, mode = SurvivalController().choose(data, game.memory.current)
                self.assertEqual(mode, "improve_" + slot)
                data = game.perform_action(action)
                self.assertEqual(data["observation"]["player"][slot], start["player"][slot])
            self.assertEqual(data["observation"]["inventory"]["free_slots"], start["inventory"]["free_slots"])
            self.assertEqual(data["observation"]["elapsed_ticks"], 4)

    def test_collect(self):
        for _ in range(4):
            with GameClient(local_only=True) as game:
                controller = SurvivalController()
                data = game.reset_game()
                for _ in range(90):
                    before = data["observation"]
                    action, mode = controller.choose(data, game.memory.current)
                    if action is None:
                        break
                    self.assertTrue(data["mask"][data["candidates"].index(action)])
                    collecting = action["id"] == "PICK_UP"
                    if collecting:
                        cell = action["params"]["cell"]
                        item = next(t["loot"] for t in before["cells"] if t["cell"] == cell and t["visible"])
                        with self.assertRaises(BridgeError) as error:
                            game.perform_action({"id": "PICK_UP", "params": {"cell": [9000, 9000]}})
                        self.assertEqual(error.exception.code, "invalid_action")
                        self.assertEqual(game.get_observation()["observation"], before)
                    try:
                        data = game.perform_action(action)
                    except BridgeError as error:
                        if error.code == "unsupported_prompt":
                            break
                        raise
                    if data["phase"] != "ready" or data["outcome"] == "blocked":
                        break
                    if collecting:
                        after = game.get_observation()["observation"]
                        self.assertEqual(after, data["observation"])
                        self.assertEqual(after["player"]["cell"], cell)
                        self.assertTrue(data["pickup"]["verified"])
                        self.assertEqual(data["pickup"]["delta"], item["count"])
                        if item["category"] in ("gold", "key"):
                            continue

                        def count(obs):
                            return sum(i["count"] for i in obs["inventory"]["items"]
                                       if i["category"] == item["category"] and i["label"] == item["label"])

                        self.assertEqual(count(after) - count(before), item["count"])
                        print("Collected", item["label"], cell, count(before), "->", count(after))
                        return
        self.fail("No verified bag pickup in four unseeded runs")
