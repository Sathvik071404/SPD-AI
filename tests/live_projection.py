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
                            ROOT / "tests/java/FloorViewTest.java"], cwd=tmp, check=True, timeout=60)
            subprocess.run([java / "java.exe", "-ea", f"-Duser.home={tmp}", "-cp",
                            f"classes;{jars}", "spdai.FloorViewTest"], cwd=tmp, check=True, timeout=30)
