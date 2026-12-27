"""Pair two frozen checkpoints on the existing 12 benchmark seeds without training."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import io
import json
from pathlib import Path

import torch

from .policy import extend_v8
from .train import EVAL_SEEDS, collect_episode


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("models", nargs=2, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    torch.set_num_threads(1)
    models = []
    for path in args.models:
        raw = path.read_bytes()
        state = torch.load(io.BytesIO(raw), map_location="cpu", weights_only=True)
        models.append((path.stem, sha256(raw).hexdigest(), extend_v8(state)))
    with args.out.open("x", encoding="utf-8") as out, ThreadPoolExecutor(2) as pool:
        for i, seed in enumerate(EVAL_SEEDS):
            jobs = [pool.submit(collect_episode, weights, seed, i, 1000, False, True)
                    for _, _, weights in models]
            for (name, digest, _), job in zip(models, jobs):
                _, depth, score, stats, _, fault = job.result()
                row = dict(name=name, checkpoint=digest, seed=seed, depth=depth,
                           score=round(score, 4), stats=dict(stats), fault=fault)
                print(json.dumps(row), file=out, flush=True)
                print(name, seed, fault or depth, flush=True)


if __name__ == "__main__":
    main()
