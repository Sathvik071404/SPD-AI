"""Compare public projections of paired official game states in a disposable JVM."""

import json
import shutil
import subprocess
import tempfile
import unittest

from bridge.client import GAME, ROOT, PROFILE, jdk_bin
from bridge.explore import Explorer


class ProjectionTest(unittest.TestCase):
    def test_hidden_state_and_memory(self):
        java = jdk_bin()
        jars = GAME / "app" / "*"
        with tempfile.TemporaryDirectory(prefix="spd-ai-view-") as tmp:
            shutil.copyfile(PROFILE / "journal.dat", tmp + "/journal.dat")
            subprocess.run([java / "javac.exe", "--release", "17", "-encoding", "UTF-8",
                            "-cp", jars, "-d", "classes", *sorted((ROOT / "bridge/java").glob("*.java")),
                            *sorted((ROOT / "tests/java").glob("*.java"))], cwd=tmp, check=True, timeout=60)
            for fixture in ("FloorViewTest", "VisionTest", "ShopTest", "RogueActionsTest"):
                with self.subTest(fixture=fixture):
                    result = subprocess.run([java / "java.exe", "-ea", f"-Duser.home={tmp}", "-cp",
                                             f"classes;{jars}", f"spdai.{fixture}", ROOT / "config/rogue_build.json"], cwd=tmp, check=True,
                                            stdout=subprocess.PIPE, timeout=60)
                    if fixture == "VisionTest":
                        self.check_generated_floors(result.stdout)

    def check_generated_floors(self, output):
        planner = Explorer()
        snapshots = [json.loads(line) for line in output.splitlines()]
        self.assertEqual([s["observation"]["player"]["floor"] for s in snapshots], list(range(21, 27)))
        for data in snapshots:
            obs = data["observation"]
            depth = obs["player"]["floor"]
            action, stop = planner.choose(data)
            print("Generated floor", depth, "distance", obs["vision"]["view_distance"],
                  "visible", len(obs["cells"]), "decision", stop or action["id"])
            if depth <= 24:
                self.assertIsNone(stop)
            if action:
                self.assertTrue(data["mask"][data["candidates"].index(action)])
                self.assertIn(tuple(action["params"]["cell"]), planner.memory.current.visible)
        self.assertEqual(len(planner.memory.floors), 6)
