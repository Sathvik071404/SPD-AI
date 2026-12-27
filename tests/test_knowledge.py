"""Validate the versioned studies independently from the player."""
import json
import unittest

from bridge.client import ROOT, fixed_build, unique_keys


class KnowledgeTest(unittest.TestCase):
    def test_record_contract(self):
        for name in ("enemies", "bosses", "rogue", "supplies"):
            with self.subTest(study=name):
                data = json.loads((ROOT / "knowledge" / f"{name}.json").read_bytes(), object_pairs_hook=unique_keys)
                self.assertEqual((data["version"], data["game"]), (1, fixed_build()["game_version"]))
                sources = {s["id"]: s["url"] for s in data["sources"]}
                self.assertEqual(len(sources), len(data["sources"]))
                self.assertIn("0fbf411d7e785c4cd99e2459d5361e2c534d65f6", sources["official"])
                entries = data["entries"]
                self.assertEqual(len(entries), len({e["id"] for e in entries}))
                for record in entries:
                    for key in ("facts", "observe", "proposal_features", "strategy", "reward", "refs", "source_ids"):
                        self.assertTrue(record[key], (record["id"], key))
                    self.assertLessEqual(set(record["source_ids"]), sources.keys())
                    self.assertIn("official", record["source_ids"])
                if name == "bosses":
                    self.assertEqual(sorted(e["depth"] for e in entries), [5, 10, 15, 20, 25])
