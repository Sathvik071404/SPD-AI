"""Disposable SPD worker. Windows desktop or display-free Windows/Linux training."""

import hashlib
from functools import lru_cache
import json
import os
from pathlib import Path
import queue
import shutil
import subprocess
import sys
import tempfile
import threading

from .memory import SpatialMemory


ROOT = Path(__file__).resolve().parents[1]
GAME = Path(os.environ["SPD_AI_GAME"]) if "SPD_AI_GAME" in os.environ else Path.home() / "Downloads" / "ShatteredPD-v4.0.3-Windows"
PROFILE = Path(os.environ["SPD_AI_PROFILE"]) if "SPD_AI_PROFILE" in os.environ else Path(os.environ.get("APPDATA", Path.home())) / ".shatteredpixel" / "Shattered Pixel Dungeon"
MAX_LINE = 1024 * 1024
# Phase 1 JSON normalized with sorted keys. Whitespace and member order are immaterial.
BUILD_SHA256 = "4afb257cde6a2d4381b22ab3b6bfc35e1c268d3e7943e5075f5c769c75236f2f"


def unique_keys(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate JSON key")
    return result


def fixed_build(path=ROOT / "config" / "rogue_build.json"):
    data = json.loads(path.read_bytes(), object_pairs_hook=unique_keys)
    normalized = json.dumps(data, sort_keys=True, allow_nan=False).encode()
    if hashlib.sha256(normalized).hexdigest() != BUILD_SHA256:
        raise ValueError("Build differs from the pinned Phase 1 Rogue allocation")
    return data


def jdk_bin():
    if "SPD_AI_JDK" in os.environ:
        return Path(os.environ["SPD_AI_JDK"]).resolve() / "bin"
    installed = sorted((Path(os.environ["ProgramFiles"]) / "Microsoft").glob("jdk-17*/bin")) if os.name == "nt" else []
    if installed:
        return installed[-1]
    compiler = shutil.which("javac")
    if not compiler:
        raise RuntimeError("Set SPD_AI_JDK to the JDK 17 installation directory")
    return Path(compiler).parent


@lru_cache(maxsize=4)
def compile_bridge(java, jars, sources):
    classes = tempfile.TemporaryDirectory(prefix="spd-classes-")
    subprocess.run([java / "javac", "--release", "17", "-encoding", "UTF-8",
                    "-cp", jars, "-d", classes.name, *(p for p, _ in sources)],
                   check=True, timeout=60)
    return classes


class BridgeError(RuntimeError):
    def __init__(self, error):
        self.code = error["code"]
        self.consumed = error["consumed"]
        super().__init__(self.code)


class GameClient:
    """Use as a context manager. One caller and one outstanding request per JVM."""

    def __init__(self, *, game=GAME, badges=PROFILE / "badges.dat", show=False, timeout=30, local_only=False,
                 headless=False):
        self.memory = SpatialMemory()
        self.local_only = local_only
        self.app = Path(game).resolve() / "app"
        self.badges = badges
        self.show = show
        self.headless = headless
        self.timeout = timeout
        self.episode = self.revision = self.process = None
        self._seq = 0
        self._lines = queue.Queue()

    def __enter__(self):
        if self.headless and self.show:
            raise ValueError("Headless and show are mutually exclusive")
        if sys.platform != "win32" and not (self.headless and sys.platform == "linux"):
            raise RuntimeError("Use Windows desktop or a Linux headless worker")
        if sys.platform == "win32" and sys.version_info[:2] != (3, 14):
            raise RuntimeError("Use Windows Python 3.14")
        if self.process is not None:
            raise RuntimeError("Create a new client for each run")
        self.config = fixed_build()
        for name in ("desktop-4.0.3.jar", "core-4.0.3.jar", "Shattered Pixel Dungeon.cfg"):
            if not (self.app / name).is_file():
                raise FileNotFoundError(self.app / name)
        java = jdk_bin()
        self._temp = tempfile.TemporaryDirectory(prefix="spd-ai-")
        self.directory = Path(self._temp.name).resolve()
        try:
            if self.badges is not None and Path(self.badges).is_file():
                shutil.copyfile(self.badges, self.directory / "badges.dat")
                # EntranceRoom rolls the tutorial book location outside the dungeon seed.
                journal = Path(self.badges).with_name("journal.dat")
                if journal.is_file():
                    shutil.copyfile(journal, self.directory / "journal.dat")
            jars = self.app / "*"
            sources = tuple((p, p.stat().st_mtime_ns) for p in sorted((ROOT / "bridge/java").glob("*.java")))
            self.classes = compile_bridge(java, jars, sources)
            self.process = subprocess.Popen(
                [java / "java", "--enable-native-access=ALL-UNNAMED", "-Xmx384m", "-XX:ActiveProcessorCount=2",
                 f"-Duser.home={self.directory}", f"-Dspdai.show={str(self.show).lower()}",
                 f"-Dspdai.headless={str(self.headless).lower()}", "-Duser.language=en", "-Duser.country=US",
                 "-cp", f"{self.classes.name}{os.pathsep}{jars}", "spdai.Bridge"],
                cwd=self.directory, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                # Game logs may include private state. Keep them off the protocol.
                stderr=subprocess.DEVNULL,
            )
            self._reader = threading.Thread(target=self._read, daemon=True)
            self._reader.start()
            return self
        except BaseException:
            self.close()
            raise

    def _read(self):
        while True:
            line = self.process.stdout.readline(MAX_LINE + 2)
            self._lines.put(line)
            if not line or not line.endswith(b"\n"):
                return

    def _exchange(self, message):
        raw = json.dumps(message, allow_nan=False).encode()
        if len(raw) > MAX_LINE:
            raise ValueError("Request exceeds 1 MiB")
        try:
            self.process.stdin.write(raw + b"\n")
            self.process.stdin.flush()
            line = self._lines.get(timeout=self.timeout)
            if not line.endswith(b"\n") or len(line) > MAX_LINE + 1:
                raise RuntimeError("Game stopped or sent an invalid frame")
            response = json.loads(line.decode(), object_pairs_hook=unique_keys)
            if response["v"] != 1 or response["id"] != message["id"]:
                raise RuntimeError("Mismatched response")
            if not response["ok"]:
                raise BridgeError(response["error"])
            obs = response["data"].get("observation")
            if obs is not None:
                floor = self.memory.observe(response["episode"], obs)
                obs["vision"]["fov"] = [tile["cell"] for tile in obs["cells"]]
                for tile in obs["cells"]:
                    tile["last_seen"] = obs["elapsed_ticks"]
                if not self.local_only:
                    obs["cells"].extend(floor.remembered_cells())
            elif response["data"].get("phase") == "terminal" and self.memory.current:
                self.memory.current.visible.clear()
            return response
        except BridgeError as error:
            if error.consumed or error.code in {"unsupported_prompt", "unexpected_progress"}:
                self.close()
            raise
        except queue.Empty as error:
            self.close()
            raise TimeoutError("Game response timed out. Discard this episode.") from error
        except Exception:
            self.close()
            raise

    def _request(self, op, **args):
        self._seq += 1
        message = {"v": 1, "id": f"r{self._seq}", "op": op, "args": args}
        if op != "reset_game":
            if self.episode is None:
                raise RuntimeError("Call reset_game first")
            message["episode"] = self.episode
        if op == "perform_action":
            message["revision"] = self.revision
        reply = self._exchange(message)
        expected = 0 if self.revision is None else self.revision + int(op == "perform_action")
        if reply["revision"] != expected or (self.episode and reply["episode"] != self.episode):
            self.close()
            raise RuntimeError("Unexpected episode or revision")
        self.episode, self.revision = reply["episode"], reply["revision"]
        return reply["data"]

    def reset_game(self, seed_text=None):
        args = {} if seed_text is None else {"seed_text": seed_text}
        return self._request("reset_game", config_version=self.config["config_version"], **args)

    def get_observation(self):
        return self._request("get_observation")

    def perform_action(self, action):
        return self._request("perform_action", action=action)

    def get_game_status(self):
        return self._request("get_game_status")

    def close(self):
        if self.process is not None and not self.process.stdin.closed:
            try:
                self.process.stdin.close()
            except BrokenPipeError:
                pass
            try:
                self.process.wait(timeout=6)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait()
            self._reader.join()
            self.process.stdout.close()
        self._temp.cleanup()

    def __exit__(self, *exc):
        self.close()
