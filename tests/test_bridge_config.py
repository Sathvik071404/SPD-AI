"""The launch guard must reject changes before spawning any process."""

import json
from pathlib import Path
import tempfile
import unittest

from bridge.client import fixed_build


class BuildGuardTest(unittest.TestCase):
    def test_pinned_build(self):
        self.assertEqual(fixed_build()["game_version_code"], 932)

    def test_rank_swap_and_duplicate_key(self):
        data = fixed_build()
        data["talents"]["tier_1"].update({"Sucker Punch": 2, "Cached Rations": 1})
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "build.json"
            path.write_text(json.dumps(data), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "pinned"):
                fixed_build(path)
            path.write_text('{"class":"Rogue",' + json.dumps(fixed_build())[1:], encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Duplicate"):
                fixed_build(path)
