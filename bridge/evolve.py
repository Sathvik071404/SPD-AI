"""Evolutionary tournament (elitism + Gaussian mutation + culling) with on-policy PPO.

Only saved policy checkpoints play the game inside headless isolated workers.
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import random
from time import perf_counter

import torch

from .policy import ActorCritic, extend_v8
from .train import EVAL_SEEDS, compute_gae, evaluate, ppo_update, random_seed, collect_episode


def mutate_state(state_dict, sigma, gen):
    # Relative per-tensor Gaussian noise keeps small actor weights and large priors balanced.
    out = {}
    for k, v in state_dict.items():
        if v.is_floating_point():
            scale = sigma * max(float(v.std(unbiased=False).item()), 1e-3) if v.numel() > 1 else sigma
            noise = torch.randn(v.shape, generator=gen, dtype=v.dtype) * scale
            out[k] = (v.detach() + noise).clone()
        else:
            out[k] = v.detach().clone()
    return out


def rank_candidates(results, expected_matches=None):
    """Prioritize completed pairs, victories and avoiding floor stalls before dense rewards."""
    ranked = []
    for item in results:
        if not item["valid"]:
            continue
        complete = (expected_matches is None) or (item["valid"] == expected_matches)
        score = (
            complete,
            item["valid"],
            item.get("wins", 0),
            -item.get("floor_caps", 0),
            item["mean_return"],
            item["mean_depth"],
            item["defeats"],
            -item["losses"],
        )
        ranked.append((score, item))
    ranked.sort(key=lambda pair: pair[0], reverse=True)
    return [item for _, item in ranked]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--init", type=Path, default=Path("checkpoints/v2_ppo.pt"))
    parser.add_argument("--pop-dir", type=Path, default=Path("checkpoints/pop"))
    parser.add_argument("--champion", type=Path, default=Path("checkpoints/v2_champion.pt"))
    parser.add_argument("--log", type=Path, default=Path("checkpoints/tournament.jsonl"))
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--generations", type=int, default=6)
    parser.add_argument("--pop-size", type=int, default=2)
    parser.add_argument("--elites", type=int, default=1)
    parser.add_argument("--matches", type=int, default=3)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--max-steps", type=int, default=600)
    parser.add_argument("--sigma", type=float, default=0.05)
    parser.add_argument("--ppo-epochs", type=int, default=2)
    parser.add_argument("--lr", type=float, default=3e-4)
    parser.add_argument("--eval-every", type=int, default=2)
    parser.add_argument("--eval-steps", type=int, default=600)
    parser.add_argument("--seed", type=int, default=2026)
    args = parser.parse_args()

    if args.elites < 1 or args.elites >= args.pop_size:
        raise ValueError("Require 1 <= elites < pop_size")

    torch.set_num_threads(1)
    torch.manual_seed(args.seed)
    rng = random.Random(args.seed)
    tgen = torch.Generator().manual_seed(args.seed)

    args.pop_dir.mkdir(parents=True, exist_ok=True)
    args.champion.parent.mkdir(parents=True, exist_ok=True)
    args.log.parent.mkdir(parents=True, exist_ok=True)

    if any(args.pop_dir.glob("*.pt")):
        raise FileExistsError("Use a fresh population directory to preserve previous checkpoints")

    start_path = args.champion if args.resume else args.init
    if not args.resume and args.champion.exists():
        raise FileExistsError("Choose a fresh champion path or resume explicitly")
    original = torch.load(start_path, map_location="cpu", weights_only=True)
    base_sd = extend_v8(original)
    base_ev = evaluate(base_sd, args.eval_steps, args.workers, greedy=True)
    min_eval_ok = len(EVAL_SEEDS)
    best_eval_score = (base_ev["eval_wins"], base_ev["eval_mean_depth"], base_ev["eval_mean_return"], base_ev["eval_defeats"]) if base_ev["eval_ok"] >= min_eval_ok else None
    best_eval_info = dict(gen=0, leader=str(start_path), **base_ev)
    if best_eval_score is not None and not args.resume:
        torch.save(base_sd, args.champion)
    print(json.dumps(dict(baseline=best_eval_info)), flush=True)

    # Initialize generation 0: 1 exact parent + (pop_size - 1) mutated children.
    population = []
    for slot in range(args.pop_size):
        cid = f"g0_c{slot}"
        if slot == 0:
            sd = {k: v.detach().clone() for k, v in base_sd.items()}
        else:
            sd = mutate_state(extend_v8(original, guided=slot == 1), args.sigma, tgen)
        path = args.pop_dir / f"{cid}.pt"
        torch.save(sd, path)
        population.append(dict(id=cid, parent=str(start_path) if slot == 0 else "g0_c0", sigma=0.0 if slot == 0 else args.sigma, path=path, sd=sd))

    for gen_idx in range(1, args.generations + 1):
        started = perf_counter()
        seeds = [random_seed(rng) for _ in range(args.matches)]
        jobs = []
        for cand in population:
            for m_idx, seed_code in enumerate(seeds):
                jobs.append((cand, m_idx, seed_code))

        # Only checkpoints act inside GameClient workers.
        per_cand = {c["id"]: dict(segments=[], depths=[], returns=[], stats=Counter(), faults=Counter()) for c in population}
        with ThreadPoolExecutor(args.workers) as pool:
            futs = [
                (cand["id"], pool.submit(collect_episode, cand["sd"], seed_code,
                                         gen_idx * 10000 + m_idx, args.max_steps, False, False))
                for cand, m_idx, seed_code in jobs
            ]
            for cid, fut in futs:
                trans, depth, ret, stats, boot, err = fut.result()
                rec = per_cand[cid]
                if err is not None:
                    rec["faults"][err] += 1
                    continue
                if trans:
                    rec["segments"].append((trans, boot))
                    rec["depths"].append(depth)
                    rec["returns"].append(ret)
                    rec["stats"].update(stats)

        summaries = []
        total_steps = 0
        faults_total = Counter()
        for cand in population:
            rec = per_cand[cand["id"]]
            valid = len(rec["returns"])
            total_steps += rec["stats"]["steps"]
            faults_total.update(rec["faults"])
            summaries.append(dict(
                id=cand["id"],
                parent=cand["parent"],
                sigma=cand["sigma"],
                valid=valid,
                steps=rec["stats"]["steps"],
                mean_return=round(sum(rec["returns"]) / valid, 4) if valid else -999.0,
                mean_depth=round(sum(rec["depths"]) / valid, 2) if valid else 0.0,
                max_depth=max(rec["depths"], default=0),
                defeats=rec["stats"]["defeats"],
                wins=rec["stats"]["won"],
                losses=rec["stats"]["lost"],
                floor_caps=rec["stats"]["floor_cap"],
                faults=dict(rec["faults"]),
                path=cand["path"],
                sd=cand["sd"],
                segments=rec["segments"],
            ))

        ranked = rank_candidates(summaries, expected_matches=args.matches)
        if not ranked:
            line = json.dumps(dict(gen=gen_idx, error="all_candidates_faulted", faults=dict(faults_total)))
            print(line, flush=True)
            with args.log.open("a", encoding="utf-8") as fh:
                fh.write(line + "\n")
            continue

        survivors = ranked[:args.elites]
        survivor_ids = {s["id"] for s in survivors}
        killed = [s["id"] for s in summaries if s["id"] not in survivor_ids]

        # Kill (delete) losing candidate files.
        for s in summaries:
            if s["id"] in killed and s["path"].exists():
                s["path"].unlink()

        # On-policy PPO step strictly on the top survivor's own collected trajectories; keep pre-PPO copy too.
        ppo_metrics = {}
        leader = survivors[0]
        pre_ppo_sd = {k: v.detach().clone() for k, v in leader["sd"].items()}
        if args.ppo_epochs > 0 and leader["segments"]:
            model = ActorCritic()
            model.load_state_dict(leader["sd"])
            opt = torch.optim.Adam(model.parameters(), lr=args.lr)
            batch = compute_gae(leader["segments"])
            ppo_metrics = ppo_update(model, opt, batch, epochs=args.ppo_epochs, rng=rng)
            leader["sd"] = {k: v.detach().clone() for k, v in model.state_dict().items()}
            torch.save(leader["sd"], leader["path"])

        elapsed = perf_counter() - started
        record = dict(
            gen=gen_idx,
            seeds=seeds,
            steps=total_steps,
            steps_per_s=round(total_steps / max(elapsed, 1e-6), 2),
            leader=leader["id"],
            leader_return=leader["mean_return"],
            leader_depth=leader["mean_depth"],
            leader_max_depth=leader["max_depth"],
            leader_defeats=leader["defeats"],
            leader_wins=leader["wins"],
            candidates=[{key: s[key] for key in ("id", "parent", "sigma", "valid", "steps",
                        "mean_return", "mean_depth", "max_depth", "defeats", "wins", "losses", "floor_caps", "faults")}
                        for s in summaries],
            survivors=[dict(id=s["id"], ret=s["mean_return"], depth=s["mean_depth"], defeats=s["defeats"], wins=s["wins"], faults=s["faults"]) for s in survivors],
            killed=killed,
            faults=dict(faults_total),
            ppo=ppo_metrics,
        )

        # Held-out evaluation on disjoint EVAL_SEEDS.
        if args.eval_every and (gen_idx % args.eval_every == 0 or gen_idx == args.generations):
            ev = evaluate(leader["sd"], args.eval_steps, args.workers, greedy=True)
            record.update(ev)
            ev_score = (ev["eval_wins"], ev["eval_mean_depth"], ev["eval_mean_return"], ev["eval_defeats"])
            if ev["eval_ok"] == min_eval_ok and best_eval_score is not None and ev_score > best_eval_score:
                best_eval_score = ev_score
                best_eval_info = dict(gen=gen_idx, leader=leader["id"], **ev)
                torch.save(leader["sd"], args.champion)
                record["promoted_champion"] = True
            else:
                record["promoted_champion"] = False

        line = json.dumps(record)
        print(line, flush=True)
        with args.log.open("a", encoding="utf-8") as fh:
            fh.write(line + "\n")

        # Build next generation: keep pre-PPO leader + PPO leader (or elites) unmutated, mutate rest.
        if gen_idx < args.generations:
            next_pop = []
            elite_sds = [(leader["id"] + "_ppo", leader["sd"]), (leader["id"] + "_pre", pre_ppo_sd)]
            for s in survivors[1:]:
                elite_sds.append((s["id"], s["sd"]))
            for idx, (pid, sd_src) in enumerate(elite_sds[:args.elites]):
                cid = f"g{gen_idx}_e{idx}"
                path = args.pop_dir / f"{cid}.pt"
                sd = {k: v.detach().clone() for k, v in sd_src.items()}
                torch.save(sd, path)
                next_pop.append(dict(id=cid, parent=pid, sigma=0.0, path=path, sd=sd))
            slot = 0
            while len(next_pop) < args.pop_size:
                parent = survivors[slot % len(survivors)]
                cid = f"g{gen_idx}_m{slot}"
                path = args.pop_dir / f"{cid}.pt"
                sd = mutate_state(parent["sd"], args.sigma, tgen)
                torch.save(sd, path)
                next_pop.append(dict(id=cid, parent=parent["id"], sigma=args.sigma, path=path, sd=sd))
                slot += 1
            # Remove prior-gen survivor files replaced by new-gen ids.
            for s in survivors:
                if s["path"].exists():
                    s["path"].unlink()
            population = next_pop

    if best_eval_score is not None:
        print(json.dumps(dict(final_champion=best_eval_info, path=str(args.champion))), flush=True)
    else:
        print(json.dumps(dict(no_promotion="incomplete baseline")), flush=True)


if __name__ == "__main__":
    main()
