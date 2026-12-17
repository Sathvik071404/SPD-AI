"""Compare public projections of paired official game states in a disposable JVM."""

import subprocess
import tempfile
import unittest

from bridge.client import GAME, ROOT, jdk_bin


class ProjectionTest(unittest.TestCase):
    def test_hidden_state_and_memory(self):
        java = jdk_bin()
        jars = GAME / "app" / "*"
        with tempfile.TemporaryDirectory(prefix="spd-ai-view-") as tmp:
            subprocess.run([java / "javac.exe", "--release", "17", "-encoding", "UTF-8",
                            "-cp", jars, "-d", "classes", *sorted((ROOT / "bridge/java").glob("*.java")),
                            *sorted((ROOT / "tests/java").glob("*.java"))], cwd=tmp, check=True, timeout=60)
            for fixture in ("FloorViewTest", "VisionTest"):
                with self.subTest(fixture=fixture):
                    subprocess.run([java / "java.exe", "-ea", f"-Duser.home={tmp}", "-cp",
                                    f"classes;{jars}", f"spdai.{fixture}"], cwd=tmp, check=True, timeout=30)
