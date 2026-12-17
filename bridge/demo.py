"""Run with the project venv using python -m bridge.demo [--show]."""

import argparse
import json
import time

from .client import GAME, BridgeError, GameClient


def summary(data):
    obs = data["observation"]
    vision = {k: v for k, v in obs["vision"].items() if k != "fov"}
    return json.dumps({k: obs[k] for k in ("player", "rogue", "elapsed_ticks")}
                      | {"known_cells": len(obs["cells"]), "entities": obs["entities"], "vision": vision})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", default=GAME, help="Windows 4.0.3 package directory")
    parser.add_argument("--show", action="store_true", help="Show the game before and after WAIT")
    args = parser.parse_args()
    with GameClient(game=args.game, show=args.show) as client:
        initial = client.reset_game()
        print("reset_game", summary(initial), flush=True)
        first = client.get_observation()
        if args.show:
            time.sleep(3)
        second = client.get_observation()
        if initial != first or first != second or client.revision != 0:
            raise RuntimeError("Observation changed without input")
        before = first["observation"]["elapsed_ticks"]
        print(f"get_observation twice  tick {before}, identical snapshots", flush=True)
        action = {"id": "WAIT", "params": {}}
        if first["candidates"][0] != action or not first["mask"][0]:
            raise RuntimeError("WAIT unavailable")
        updated = client.perform_action(action)
        after = client.get_observation()
        status = client.get_game_status()
        print("perform_action WAIT", summary(updated), flush=True)
        print("get_game_status", json.dumps(status), flush=True)
        if (updated["outcome"] != "applied" or updated["observation"] != after["observation"]
                or after["observation"]["elapsed_ticks"] != before + 1
                or client.revision != 1 or status != {"phase": "ready", "result": None}):
            raise RuntimeError("Live turn verification failed")
        if args.show:
            time.sleep(4)
    if client.process.returncode != 0 or client.directory.exists():
        raise RuntimeError("Worker shutdown failed")
    print(f"PASS  Rogue advanced exactly one tick ({before} -> {before + 1}). Worker removed.")


if __name__ == "__main__":
    try:
        main()
    except BridgeError as error:
        if error.code == "rogue_locked":
            raise SystemExit("The copied Windows profile needs an earned Rogue badge.") from error
        raise
