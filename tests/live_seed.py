"""Fresh seeded processes, no manually selected gameplay inputs."""
import unittest
from pathlib import Path
import tempfile

import torch

from bridge.client import GameClient
from bridge.policy import ActorCritic, Player
from live_bridge import fingerprint
from test_integrity_audit import audit_public


class SeedTest(unittest.TestCase):
    def test_two_independent_workers(self):
        before = fingerprint()
        self.addCleanup(lambda: self.assertEqual(before, fingerprint()))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "policy.pt"
            torch.save(ActorCritic().state_dict(), path)
            starts = []
            for headless in (True, True, False):
                with GameClient(headless=headless, local_only=True) as game:
                    data = game.reset_game("ABC-DEF-GHI")
                    starts.append(data)
                    self.assertEqual(data, game.get_observation())
                    self.assertEqual(game.get_game_status()["phase"], "ready")
                    player, verifier = Player(path, 8), Player(path, 8)
                    for _ in range(8):
                        audit_public(data["observation"])
                        move, _ = player.decide(data, game.memory.current)
                        self.assertEqual(move, verifier.decide(data, game.memory.current)[0])
                        data = game.perform_action(move)
                        if data["phase"] == "terminal":
                            break
            self.assertEqual(starts[0], starts[1])
            self.assertEqual(starts[0]["observation"]["cells"], starts[2]["observation"]["cells"])
