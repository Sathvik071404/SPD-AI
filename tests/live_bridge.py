"""Explicit Windows integration suite. Uses the actual packaged game and an earned badge."""

import hashlib
import json
import time
import unittest

from bridge.client import BridgeError, GAME, GameClient, PROFILE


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
            self.assertEqual(initial["candidates"], [WAIT])
            self.assertEqual(initial["mask"], [True])
            obs = initial["observation"]
            self.assertEqual(set(obs), {"elapsed_ticks", "player", "rogue", "cells", "entities"})
            cells = {tuple(t["cell"]): t for t in obs["cells"]}
            self.assertEqual(len(cells), len(obs["cells"]))
            self.assertEqual(cells[0, 0]["terrain"], "stairs_up")
            self.assertTrue(all(t["visible"] for t in cells.values()))
            self.assertTrue(any(t["walkable"] for t in cells.values()))
            self.assertTrue(all(tuple(e["cell"]) in cells for e in obs["entities"]))
            self.assertEqual(obs["elapsed_ticks"], 0)
            self.assertEqual(obs["player"], {
                "class": "Rogue", "subclass": None, "armor_ability": None,
                "hp": 20, "max_hp": 20, "level": 1, "floor": 1, "cell": [0, 0],
                "hunger": "normal", "shield": 0,
            })
            self.assertEqual(obs["rogue"], {"invisible": False, "cloak_charge": 3, "cloak_cap": 3})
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
            for action in ({"id": "MOVE", "params": {}}, {"id": "WAIT", "params": {"extra": 1}}):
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
