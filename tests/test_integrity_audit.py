"""Release identity, public observation and checkpoint selection checks."""
from hashlib import sha256
from pathlib import Path
import tempfile
import unittest

import torch

from bridge.client import GAME, ROOT
from bridge.policy import ActorCritic, Player


PINNED = {
    "core": "ec413aec103e3db762c5ccb91dd17ddfc7f0091c90b85d4ee269943ce4441330",
    "SPD-classes": "c53c98fb23f24e57f5d4114e737dfa9ffaad8ffbf4ce2887e841f73a413c7ec3",
    "desktop": "0976b88673e442e8ec054e00f21d77fff048db271d09a59bb247337695e883be",
}


def audit_public(obs):
    if obs is None:
        return
    for tile in obs["cells"]:
        if not tile["visible"] or "secret" in tile["terrain"]:
            raise ValueError("nonpublic terrain")
        if "container" in tile and "loot" in tile:
            raise ValueError("container contents")
    cells = {tuple(t["cell"]) for t in obs["cells"]}
    for enemy in obs["entities"]:
        if tuple(enemy["cell"]) not in cells or set(enemy) - {
            "cell", "label", "kind", "type", "distance", "adjacent", "handle",
            "observed_at", "effects", "health_bar", "active", "shielded", "supercharged", "pump_warning"
        }:
            raise ValueError("nonpublic entity")
    for item in obs["inventory"]["items"] + [t["loot"] for t in obs["cells"] if "loot" in t]:
        if not item["identified"] and ("effect" in item or "use" in item):
            raise ValueError("unknown item effect")
    if set(obs) - {"revision", "elapsed_ticks", "branch", "cells", "entities", "inventory",
                   "player", "vision", "rogue", "prompt"}:
        raise ValueError("unapproved observation")


class IntegrityTest(unittest.TestCase):
    def test_engine(self):
        for module, expected in PINNED.items():
            path = GAME / "app" / f"{module}-4.0.3.jar"
            self.assertEqual(sha256(path.read_bytes()).hexdigest(), expected)
        for source in (ROOT / "bridge/java").glob("*.java"):
            self.assertTrue(source.read_text(encoding="utf-8").startswith("package spdai;"))

    def test_disclosures(self):
        obs = dict(cells=[dict(cell=[0, 0], visible=True, terrain="floor")],
                   entities=[], inventory=dict(items=[]))
        audit_public(obs)
        for extra in [dict(seed="x"), dict(entities=[dict(cell=[0, 0], hp=7)]),
                      dict(entities=[dict(cell=[1, 2])]),
                      dict(inventory=dict(items=[dict(identified=False, effect="x")]))]:
            with self.assertRaises(ValueError):
                audit_public(obs | extra)

    def test_checkpoint_replay(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "actor.pt"
            torch.save(ActorCritic().state_dict(), path)
            a = Player(path, 17)
            b = Player(path, 17)
            self.assertEqual(a.digest, sha256(path.read_bytes()).hexdigest())
            from bridge.memory import FloorMemory
            floor = FloorMemory()
            obs = dict(player=dict(hp=20, max_hp=20, shield=0, level=1, floor=1, hunger="normal",
                                   cell=[0, 0]), rogue=dict(invisible=False), entities=[], inventory=dict(items=[]))
            data = dict(observation=obs, candidates=[dict(id=k, params={}) for k in ("WAIT","SEARCH","DESCEND")],
                        mask=[True,True,False])
            for _ in range(16):
                first = a.decide(data, floor)[0]
                self.assertEqual(first, b.decide(data, floor)[0])
                self.assertNotEqual(first["id"], "DESCEND")
