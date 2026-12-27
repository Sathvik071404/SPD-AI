"""Explicit Windows integration suite. Uses the actual packaged game and an earned badge."""

import hashlib
import json
import time
import unittest

from bridge.client import BridgeError, GAME, GameClient, PROFILE
from bridge.explore import explore


WAIT = {"id": "WAIT", "params": {}}


def fingerprint():
    files = {}
    for root in (GAME, PROFILE):
        for path in root.rglob("*"):
            if path.is_file():
                with path.open("rb") as stream:
                    files[path] = (path.stat().st_mtime_ns, hashlib.file_digest(stream, "sha256").digest())
    return files


class LiveBridgeTest(unittest.TestCase):
    def setUp(self):
        before = fingerprint()
        self.addCleanup(lambda: self.assertEqual(before, fingerprint()))

    def test_rogue_wait_and_replay(self):
        with GameClient() as game:
            initial = game.reset_game()
            self.assertEqual(game.revision, 0)
            self.assertEqual(initial["phase"], "ready")
            self.assertEqual(initial["candidates"][0], WAIT)
            self.assertIs(initial["mask"][0], True)
            obs = initial["observation"]
            self.assertEqual(set(obs), {"elapsed_ticks", "player", "rogue", "cells", "entities", "vision",
                                        "branch", "revision", "inventory"})
            self.assertEqual(obs["revision"], 0)
            self.assertEqual(obs["branch"], 0)
            self.assertEqual(obs["vision"], {"view_distance": 8, "sense_distance": 1,
                                             "effects": {}, "torch_count": 0,
                                             "fov": [t["cell"] for t in obs["cells"]]})
            cells = {tuple(t["cell"]): t for t in obs["cells"]}
            self.assertEqual(len(cells), len(obs["cells"]))
            self.assertEqual(cells[0, 0]["terrain"], "stairs_up")
            self.assertTrue(all(t["visible"] for t in cells.values()))
            self.assertTrue(any(t["walkable"] for t in cells.values()))
            self.assertTrue(all(tuple(e["cell"]) in cells for e in obs["entities"]))
            self.assertEqual(obs["elapsed_ticks"], 0)
            player = obs["player"].copy()
            self.assertFalse(any(player.pop("talents").values()))
            self.assertFalse(any(player.pop("points")))
            self.assertFalse(any(player.pop("bonus_points")))
            self.assertTrue(player.pop("armor"))
            self.assertTrue(player.pop("weapon"))
            self.assertEqual(player, {
                "xp": 0, "next_level_xp": 10, "strength": 10, "charmed": False, "effects": [],
                "class": "Rogue", "subclass": None, "armor_ability": None,
                "hp": 20, "max_hp": 20, "level": 1, "floor": 1, "cell": [0, 0],
                "hunger": "normal", "shield": 0, "rooted": False, "healing": False,
            })
            self.assertFalse(obs["rogue"]["cloak_active"])
            self.assertEqual(obs["rogue"]["cloak_charge"], 3)
            self.assertEqual(obs["rogue"]["cloak_cap"], 3)
            profile = game.directory / "profile"
            self.assertTrue((profile / "game1/game.dat").is_file())
            self.assertTrue((profile / "settings.xml").is_file())
            self.assertFalse((profile / "badges.dat").samefile(PROFILE / "badges.dat"))
            first = game.get_observation()
            time.sleep(0.3)  # The LWJGL render loop keeps running between requests.
            self.assertEqual(initial, first)
            self.assertEqual(first, game.get_observation())
            self.assertEqual(game.revision, 0)

            with self.assertRaisesRegex(BridgeError, "already_started"):
                game.reset_game()
            for action in ({"id": "MOVE", "params": {}}, {"id": "WAIT", "params": {"extra": 1}},
                           {"id": "ATTACK", "params": {"entity": "r0_0", "cell": [1, 0]}}):
                with self.assertRaisesRegex(BridgeError, "invalid_action") as rejected:
                    game.perform_action(action)
                self.assertIs(rejected.exception.consumed, False)
            self.assertEqual(game.get_observation(), initial)

            updated = game.perform_action(WAIT)
            self.assertEqual(updated["outcome"], "applied")
            self.assertEqual(updated["observation"]["elapsed_ticks"], obs["elapsed_ticks"] + 1)
            self.assertEqual(game.revision, 1)
            # Repeat the actual wire request, including its *old* revision and ID.
            previous = {"v": 1, "op": "perform_action", "revision": 0, "episode": game.episode,
                        "args": {"action": WAIT}, "id": f"r{game._seq}"}
            replay = game._exchange(previous)
            self.assertEqual(replay["revision"], 1)
            self.assertEqual(replay["data"], updated)
            for edits, code in [
                ({"revision": 1}, "duplicate_id"),
                ({"id": "stale"}, "stale_revision"),
                ({"id": "foreign", "episode": "wrong"}, "no_episode"),
                ({"id": "version", "v": 2}, "unsupported_version"),
                ({"id": "extra", "field": 0}, "bad_request"),
            ]:
                with self.assertRaisesRegex(BridgeError, code):
                    game._exchange(previous | edits)
            self.assertEqual(game.get_observation()["observation"], updated["observation"])
            self.assertEqual(game.get_game_status(), {"phase": "ready", "result": None})
            self.assertEqual(game.revision, 1)
            # Check that a later valid action still works after all rejections.
            self.assertEqual(game.perform_action(WAIT)["observation"]["elapsed_ticks"], 2)
            self.assertEqual(game.revision, 2)
        self.assertEqual(game.process.returncode, 0)
        self.assertFalse(game.directory.exists())

    def test_adjacent_movement(self):
        with GameClient() as game:
            start = game.reset_game()
            options = start["candidates"][1:9]
            self.assertEqual([a["params"]["cell"] for a in options],
                             [[x, y] for y in (-1, 0, 1) for x in (-1, 0, 1) if x or y])
            self.assertGreaterEqual(len(start["mask"]), 9)
            step = next(a for a, ok in zip(options, start["mask"][1:9]) if ok)
            for params in ({"cell": [-2, 0]}, step["params"] | {"extra": 0}):
                with self.assertRaisesRegex(BridgeError, "invalid_action"):
                    game.perform_action({"id": "MOVE", "params": params})
            self.assertEqual(start, game.get_observation())
            after = game.perform_action(step)
            self.assertEqual(after["outcome"], "applied")
            obs = after["observation"]
            self.assertEqual(obs["player"]["cell"], step["params"]["cell"])
            self.assertEqual(obs["elapsed_ticks"], 1)
            self.assertTrue({tuple(t["cell"]) for t in start["observation"]["cells"]}
                            <= {tuple(t["cell"]) for t in obs["cells"]})
            # The adjacent entrance would trigger a transition. It must remain masked.
            stairs = {"id": "MOVE", "params": {"cell": [0, 0]}}
            self.assertFalse(after["mask"][after["candidates"].index(stairs)])
            with self.assertRaisesRegex(BridgeError, "invalid_action") as rejected:
                game.perform_action(stairs)
            self.assertFalse(rejected.exception.consumed)
            self.assertEqual(game.revision, 1)
            self.assertEqual(game.get_observation()["observation"], obs)
            self.assertEqual(game.get_game_status()["phase"], "ready")

    def test_autonomous_exploration(self):
        with GameClient() as game:
            history = []

            def check(data):
                obs = data["observation"]
                self.assertEqual(data["phase"], "ready")
                self.assertEqual(obs["player"]["class"], "Rogue")
                visible = {tuple(t["cell"]) for t in obs["cells"] if t["visible"]}
                self.assertEqual(visible, game.memory.current.visible)
                self.assertEqual(visible, set(map(tuple, obs["vision"]["fov"])))
                for t in obs["cells"]:
                    if t["visible"]:
                        self.assertEqual(t["last_seen"], obs["elapsed_ticks"])
                    else:
                        self.assertLess(t["last_seen"], obs["elapsed_ticks"])
                        self.assertFalse({"item", "trap", "plant", "container"} & t.keys())
                self.assertTrue(all(tuple(e["cell"]) in visible for e in obs["entities"]))
                for i, e in enumerate(obs["entities"]):
                    if e["kind"] != "enemy":
                        continue
                    self.assertEqual(e["handle"], f"r{game.revision}_{i}")
                    self.assertEqual(e["observed_at"], obs["elapsed_ticks"])
                    self.assertIn(e["health_bar"], range(1, 5))
                    self.assertIsInstance(e["effects"], list)
                    self.assertFalse({"hp", "max_hp", "state", "target", "enemySeen"} & e.keys())
                    distance = max(abs(x-y) for x, y in zip(e["cell"], obs["player"]["cell"]))
                    self.assertEqual(e["distance"], distance)
                    self.assertEqual(e["adjacent"], distance == 1)
                    attack = {"id": "ATTACK", "params": {"entity": e["handle"], "cell": e["cell"]}}
                    index = data["candidates"].index(attack)
                    if distance != 1:
                        self.assertFalse(data["mask"][index])
                        with self.assertRaisesRegex(BridgeError, "invalid_action") as rejected:
                            game.perform_action(attack)
                        self.assertFalse(rejected.exception.consumed)
                        self.assertEqual(game.get_observation()["observation"], obs)
                if history:
                    prior = history[-1]["observation"]
                    self.assertFalse(any(e["kind"] == "enemy" for e in prior["entities"]))
                    self.assertGreater(obs["elapsed_ticks"], prior["elapsed_ticks"])
                    self.assertGreaterEqual(len(obs["cells"]), len(prior["cells"]))
                    self.assertEqual(max(abs(x - y) for x, y in zip(
                        obs["player"]["cell"], prior["player"]["cell"])), 1)
                history.append(data)
                return data

            class CheckedGame:
                def reset_game(self):
                    return check(game.reset_game())

                def perform_action(self, action):
                    previous = history[-1]
                    index = previous["candidates"].index(action)
                    if not previous["mask"][index] or index == 0:
                        raise AssertionError("Expected an enabled step")
                    return check(game.perform_action(action))

            reason, moves, last = explore(CheckedGame(), max_steps=40, log=lambda line: None)
            self.assertIn(reason, {"enemy_visible", "step_limit", "no_reachable_frontier", "no_step"})
            self.assertGreater(moves, 0)
            self.assertEqual(game.revision, moves)
            obs = last["observation"]
            self.assertEqual(reason == "enemy_visible", any(e["kind"] == "enemy" for e in obs["entities"]))
            self.assertEqual(obs, game.get_observation()["observation"])
            self.assertEqual(game.get_game_status()["phase"], "ready")
            self.assertEqual(game.revision, moves)
            print(f"Exploration  {moves} steps, {len(history[0]['observation']['cells'])} to "
                  f"{len(obs['cells'])} cells, {reason}")

    def test_locked_profile_and_invalid_requests(self):
        with GameClient(badges=None) as game:
            for raw in (b'{"v":1,"v":1}', b'\xff', b'{"id":"bad",}', b'{}{}'):
                game.process.stdin.write(raw + b"\n")
                game.process.stdin.flush()
                reply = json.loads(game._lines.get(timeout=game.timeout))
                self.assertEqual(reply["error"], {"code": "bad_request", "consumed": False})
            reset = {"v": 1, "op": "reset_game", "args": {"config_version": 2}, "id": "build"}
            with self.assertRaisesRegex(BridgeError, "build_mismatch"):
                game._exchange(reset)
            with self.assertRaisesRegex(BridgeError, "rogue_locked"):
                game.reset_game()
            self.assertFalse((game.directory / "profile/game1").exists())
        self.assertEqual(game.process.returncode, 0)
        self.assertFalse(game.directory.exists())

    def test_timeout_discards_worker(self):
        with GameClient(timeout=0.001) as game:
            with self.assertRaises(TimeoutError):
                game.reset_game()
            self.assertIsNotNone(game.process.poll())
            self.assertFalse(game.directory.exists())
