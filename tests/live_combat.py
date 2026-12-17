"""Opt-in Windows acceptance test. Real, unseeded, disposable Rogue runs only."""

import unittest

from bridge.client import BridgeError, GameClient
from bridge.combat import CombatController, distance
from live_bridge import fingerprint


class CombatRunTest(unittest.TestCase):
    def test_melee_and_return_to_exploration(self):
        original = fingerprint()
        self.addCleanup(lambda: self.assertEqual(original, fingerprint()))
        # Layout, enemy mix, hits and retaliation vary. Never require a particular damage roll.
        for attempt in range(4):
            with GameClient(local_only=True) as game:
                if self.encounter(game, attempt):
                    return
        self.fail("No combat HP loss, confirmed defeat and exploration resumption in four fresh runs")

    def encounter(self, game, attempt):
        data = game.reset_game()
        brain = CombatController()
        kills = []
        took_damage = False
        for _ in range(60):
            before = data["observation"]
            player = before["player"]
            action, mode = brain.choose(data, game.memory.current)
            if action is None:
                return False
            self.assertTrue(data["mask"][data["candidates"].index(action)])
            attacking = action["id"] == "ATTACK"
            if attacking:
                params = action["params"]
                target = next(e for e in before["entities"] if e["handle"] == params["entity"])
                self.assertEqual(target["kind"], "enemy")
                self.assertEqual(target["cell"], params["cell"])
                self.assertIn(target["cell"], before["vision"]["fov"])
                self.assertEqual(distance(player["cell"], target["cell"]), 1)
                # A handle cannot be paired with an arbitrary position.
                forged = {"id": "ATTACK", "params": params | {"cell": player["cell"]}}
                self.reject_without_cost(game, forged, before)
            data = game.perform_action(action)
            if data["phase"] == "terminal":
                self.assertIsNone(data["observation"])
                self.assertEqual(data["mask"], [])
                return False
            self.assertEqual(data["outcome"], "applied")
            after = data["observation"]
            self.assertGreater(after["elapsed_ticks"], before["elapsed_ticks"])
            self.assertEqual(after["revision"], before["revision"] + 1)
            if attacking:
                self.assertEqual(after["player"]["cell"], player["cell"])
                # Witness net HP loss on at least one adjacent melee turn. We never
                # inspect the attacker's rolls or require a particular damage amount.
                took_damage |= after["player"]["hp"] < player["hp"]
                self.reject_without_cost(game, action, after)
                if data["defeated"]:
                    kills.append(target["type"])
                    self.assertTrue(after["player"]["xp"] > player["xp"]
                                    or after["player"]["level"] > player["level"])
                print("Melee", target["type"], "tick", after["elapsed_ticks"], "HP",
                      player["hp"], "->", after["player"]["hp"], "XP", after["player"]["xp"],
                      "defeat", data["defeated"])
            elif kills and took_damage and mode == "explore":
                self.assertFalse(any(e["kind"] == "enemy" for e in before["entities"]))
                self.assertNotEqual(after["player"]["cell"], player["cell"])
                self.assertGreater(after["player"]["hp"], 0)
                self.assertEqual(game.get_game_status()["phase"], "ready")
                print("Run", attempt + 1, "resumed after", kills, "at tick", after["elapsed_ticks"])
                return True
        return False

    def reject_without_cost(self, game, action, obs):
        with self.assertRaisesRegex(BridgeError, "invalid_action") as rejected:
            game.perform_action(action)
        self.assertFalse(rejected.exception.consumed)
        self.assertEqual(game.revision, obs["revision"])
        self.assertEqual(game.get_observation()["observation"], obs)
