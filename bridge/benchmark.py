"""Two isolated, matched-seed workers. Only a saved actor may issue gameplay inputs."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from collections import Counter
import json
from pathlib import Path
from time import perf_counter

import torch

from .client import GameClient
from .policy import ActorCritic, Player


def trial(path, seed, stream, steps, show=False):
    player = Player(path, stream)
    with GameClient(headless=not show, show=show, local_only=True) as game:
        data = game.reset_game(seed)
        assert game.get_observation() == data
        start = perf_counter()
        counts = Counter()
        depths = set()
        for _ in range(steps):
            obs = data["observation"]
            depths.add(obs["player"]["floor"])
            action, _ = player.decide(data, game.memory.current)
            counts[action["id"]] += 1
            data = game.perform_action(action)
            if data["phase"] != "ready":
                break
            if data.get("outcome") == "blocked" or data["observation"]["elapsed_ticks"] == obs["elapsed_ticks"]:
                here = tuple(obs["player"]["cell"])
                player.failed.add((here, action["id"], tuple(action["params"].get("cell", here))))
        return dict(checkpoint=player.digest, actions=counts, depths=sorted(depths),
                    result=data["result"] or "budget", seconds=round(perf_counter()-start, 3))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--checkpoint", type=Path, default=Path("checkpoints/v2_champion.pt"))
    parser.add_argument("--seed", default="ABC-DEF-GHI")
    parser.add_argument("--steps", type=int, default=120)
    parser.add_argument("--show", action="store_true")
    args = parser.parse_args()
    torch.set_num_threads(1)
    if not args.checkpoint.exists():
        if args.checkpoint != Path("checkpoints/v2_champion.pt"):
            raise FileNotFoundError(args.checkpoint)
        args.checkpoint.parent.mkdir(exist_ok=True)
        torch.manual_seed(314)
        torch.save(ActorCritic().state_dict(), args.checkpoint)
    started = perf_counter()
    with ThreadPoolExecutor(2) as pool:
        players = [pool.submit(trial, args.checkpoint, args.seed, stream, args.steps, args.show)
                   for stream in range(1 if args.show else 2)]
        matches = [p.result() for p in players]
    elapsed = perf_counter() - started
    total = sum(sum(m["actions"].values()) for m in matches)
    print(json.dumps(dict(workers=matches, aggregate_steps_per_second=round(total/elapsed, 2))))


if __name__ == "__main__":
    main()
