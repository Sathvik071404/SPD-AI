"""Disposable official Windows runs. No generated supplies, forced rolls or profile edits."""

import unittest

from bridge.client import BridgeError, GameClient
from bridge.survival import SurvivalController
from live_bridge import fingerprint


class SurvivalTest(unittest.TestCase):
    def setUp(self):
        original = fingerprint()
        self.addCleanup(lambda: self.assertEqual(original, fingerprint()))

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
