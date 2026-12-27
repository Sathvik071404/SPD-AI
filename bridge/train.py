"""Minimal pure-PyTorch masked PPO trainer over parallel headless SPD 4.0.3 workers."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import random
import string
from time import perf_counter

import torch
import torch.nn.functional as F

from .client import BridgeError, GameClient
from .policy import ActorCritic, encode, extend_v8

EVAL_SEEDS = (
    "QWE-RTY-UIO", "ZXC-VBN-MAS", "JKL-HGF-DSA", "PLM-OKN-IJB",
    "RTY-UIO-PAS", "DFG-HJK-LZX", "CVB-NMQ-WER", "TYU-IOP-ASD",
    "FGH-JKL-ZXC", "VBN-MQR-TYU", "IOP-ASD-FGH", "JKL-ZXC-VBN",
)
LETTERS = string.ascii_uppercase


def failed_key(here, action, obs=None):
    params = action["params"]
    kind = action["id"]
    items = {i["handle"]: (i["category"], i["label"]) for i in obs["inventory"]["items"]} if obs else {}
    return (here, kind, None if kind == "ZAP" else tuple(params.get("cell", here)),
            items.get(params.get("item")), items.get(params.get("target")))


def random_seed(rng):
    while True:
        code = "-".join("".join(rng.choices(LETTERS, k=3)) for _ in range(3))
        if code not in EVAL_SEEDS:
            return code


def step_reward(prev, curr, state, sparse_only=False, action_id=None, item_key=None):
    if curr["phase"] != "ready":
        return 1.0 if curr["result"] == "won" else -1.0
    if sparse_only:
        return 0.0
    p0, p1 = prev["observation"]["player"], curr["observation"]["player"]
    r1 = curr["observation"]["rogue"]
    branch = curr["observation"]["branch"]
    floor = p1["floor"]
    key = (branch, floor)
    reward = 0.0
    # Capped per-floor exploration of newly seen walkable tiles (public only).
    seen = state["seen"].setdefault(key, set())
    fresh = 0
    for tile in curr["observation"]["cells"]:
        if tile.get("visible") and tile.get("walkable"):
            pt = tuple(tile["cell"])
            if pt not in seen:
                seen.add(pt)
                fresh += 1
    cap_left = max(0, 50 - state["seen_bonus"][key])
    added = min(fresh, cap_left)
    if added:
        state["seen_bonus"][key] += added
        reward += 0.0015 * added
    if branch == 0 and floor > state["max_depth"]:
        reward += 0.06 * (floor - state["max_depth"])
        state["max_depth"] = floor
        state["steps_since_depth"] = 0
    if curr.get("defeated") is True and state["kills"][key] < 8:
        state["kills"][key] += 1
        reward += 0.03
    if curr.get("pickup", {}).get("verified") is True and state["pickups"][key] < 8:
        label = curr["pickup"].get("label", "").lower()
        # Exclude throwing-knife re-pickups to avoid throw/pickup farming loops.
        if not any(m in label for m in ("knife", "dart", "shuriken", "kunai", "spear", "bola", "tomahawk", "javelin", "trident", "cube", "club")):
            state["pickups"][key] += 1
            reward += 0.008
    if curr.get("purchase", {}).get("verified") is True and state["buys"][key] < 5:
        state["buys"][key] += 1
        reward += 0.02
    if action_id == "UPGRADE" and curr.get("outcome") == "applied":
        reward += 0.03
    if action_id == "EQUIP" and curr.get("outcome") == "applied" and item_key not in state["equips"]:
        state["equips"].add(item_key)
        reward += 0.015
    if action_id in ("ASCEND", "UNEQUIP"):
        reward -= 0.02
    if action_id == "WAIT" and not any(e["kind"] == "enemy" for e in curr["observation"]["entities"]) and not (r1.get("invisible") and (r1.get("preparation_stage") or 0) > 0):
        reward -= 0.01
    if p1["level"] > p0["level"]:
        reward += 0.03 * (p1["level"] - p0["level"])
    if p1.get("strength", 10) > state["max_strength"]:
        reward += 0.05 * (p1["strength"] - state["max_strength"])
        state["max_strength"] = p1["strength"]
    if p1.get("subclass") == "Assassin" and not state["assassin"]:
        state["assassin"] = True
        reward += 0.10
    if p1.get("armor_ability") == "Smoke Bomb" and not state["smoke"]:
        state["smoke"] = True
        reward += 0.10
    # Strong net HP loss tax (no healing refund; prevents potion/dew farming and rewards survival).
    if p1["hp"] < p0["hp"]:
        reward -= 0.20 * (p0["hp"] - p1["hp"]) / max(p0["max_hp"], 1)
    state["steps_since_depth"] += 1
    if curr.get("outcome") == "blocked":
        reward -= 0.01
    elif action_id in ("MOVE", "OPEN_DOOR") and state["visits"].get((key, tuple(p1["cell"])), 0) >= 4:
        reward -= 0.005
    elif action_id in ("DESCEND", "ASCEND") and branch == 0 and floor <= state["max_depth"]:
        reward -= 0.01
    elif state["steps_since_depth"] > 180:
        # Stalling indefinitely on an already-reached floor is strictly worse than progressing.
        reward -= 0.0025
    elif not (r1.get("invisible") and (r1.get("preparation_stage") or 0) > 0
              and any(e["kind"] == "enemy" for e in curr["observation"]["entities"])):
        reward -= 0.0005
    if action_id in ("MOVE", "OPEN_DOOR"):
        state["visits"][(key, tuple(p1["cell"]))] += 1
    return reward


def new_tracker(obs):
    key = (obs["branch"], obs["player"]["floor"])
    seen = {tuple(t["cell"]) for t in obs["cells"] if t.get("visible") and t.get("walkable")}
    return dict(
        seen={key: seen},
        seen_bonus=Counter(),
        kills=Counter(),
        pickups=Counter(),
        buys=Counter(),
        equips=set(),
        visits=Counter(),
        steps_since_depth=0,
        max_depth=obs["player"]["floor"] if obs["branch"] == 0 else 1,
        max_strength=obs["player"].get("strength", 10),
        assassin=obs["player"].get("subclass") == "Assassin",
        smoke=obs["player"].get("armor_ability") == "Smoke Bomb",
    )


def floor_limit(counts, obs, cap):
    key = (obs["branch"], obs["player"]["floor"])
    counts[key] += 1
    return counts[key] > cap


def collect_episode(state_dict, seed, sample_seed, max_steps, sparse_only, greedy=False, floor_cap=1000):
    # ponytail: one fresh JVM per episode; persistent reset reuse only if startup dominates.
    model = ActorCritic()
    model.load_state_dict(state_dict)
    model.eval()
    gen = torch.Generator().manual_seed(sample_seed)
    transitions = []
    stats = Counter()
    visits = Counter()
    failed = set()
    active_floor = None
    floor_steps = Counter()
    try:
        with GameClient(headless=True, local_only=True) as game:
            data = game.reset_game(seed)
            tracker = new_tracker(data["observation"])
            for _ in range(max_steps):
                floor = game.memory.current
                if floor is not active_floor:
                    active_floor = floor
                    visits.clear()
                    failed.clear()
                obs = data["observation"]
                if floor_limit(floor_steps, obs, floor_cap):
                    stats["floor_cap"] += 1
                    break
                with torch.no_grad():
                    s, rows, actions = encode(data, floor, visits, failed)
                    logits, value = model(s, rows)
                    log_probs = logits.log_softmax(-1)
                    idx = int(logits.argmax()) if greedy else int(
                        torch.multinomial(log_probs.exp(), 1, generator=gen)
                    )
                action = actions[idx]
                here = tuple(obs["player"]["cell"])
                visits[here] += 1
                next_data = game.perform_action(action)
                item_key = None
                if action["id"] == "EQUIP":
                    h = action["params"].get("item")
                    match = next((i for i in obs["inventory"]["items"] if i["handle"] == h), None)
                    item_key = (match["category"], match["label"]) if match else h
                rew = step_reward(data, next_data, tracker, sparse_only=sparse_only,
                                  action_id=action["id"], item_key=item_key)
                done = next_data["phase"] != "ready"
                transitions.append((s, rows, idx, float(log_probs[idx]), float(value), rew, done))
                stats["steps"] += 1
                stats[f"act:{action['id']}"] += 1
                if next_data.get("defeated") is True:
                    stats["defeats"] += 1
                if done:
                    stats["won" if next_data["result"] == "won" else "lost"] += 1
                    return transitions, tracker["max_depth"], sum(t[5] for t in transitions), stats, 0.0, None
                no_tick = (
                    action["id"] in ("DESCEND", "ASCEND", "ZAP", "THROW", "OPEN_CHEST",
                                     "UNLOCK", "MOVE", "OPEN_DOOR", "ATTACK", "SEARCH", "WAIT")
                    and next_data["observation"]["elapsed_ticks"] == obs["elapsed_ticks"]
                    and next_data["observation"]["player"]["floor"] == obs["player"]["floor"]
                )
                if next_data.get("outcome") == "blocked" or no_tick:
                    failed.add(failed_key(here, action, obs))
                data = next_data
            with torch.no_grad():
                s, rows, _ = encode(data, game.memory.current, visits, failed)
                _, bootstrap = model(s, rows)
            stats["budget"] += 1
            return transitions, tracker["max_depth"], sum(t[5] for t in transitions), stats, float(bootstrap), None
    except (BridgeError, TimeoutError, json.JSONDecodeError, RuntimeError) as exc:
        code = getattr(exc, "code", None)
        if code is None:
            code = "bad_frame" if isinstance(exc, json.JSONDecodeError) else (
                "timeout" if isinstance(exc, TimeoutError) else "runtime_error"
            )
        # Discard incomplete/unsupported episodes rather than fabricating terminal losses.
        return [], 0, 0.0, Counter(), 0.0, code


def compute_gae(segments, gamma=0.995, lam=0.95):
    batch = []
    for transitions, bootstrap in segments:
        adv = 0.0
        next_val = bootstrap
        out = [None] * len(transitions)
        for i in range(len(transitions) - 1, -1, -1):
            s, rows, idx, old_lp, val, rew, done = transitions[i]
            nonterm = 0.0 if done else 1.0
            delta = rew + gamma * next_val * nonterm - val
            adv = delta + gamma * lam * nonterm * adv
            out[i] = (s, rows, idx, old_lp, adv, adv + val)
            next_val = val
        batch.extend(out)
    return batch


def ppo_update(model, optimizer, batch, epochs=4, minibatch=64, clip_eps=0.2,
               vf_coef=0.5, ent_coef=0.0, max_kl=0.03, rng=None):
    model.train()
    advs = torch.tensor([x[4] for x in batch], dtype=torch.float32)
    advs = (advs - advs.mean()) / (advs.std(unbiased=False) + 1e-8)
    order = list(range(len(batch)))
    rng = rng or random.Random(0)
    metrics = dict(pg_loss=0.0, vf_loss=0.0, entropy=0.0, approx_kl=0.0, updates=0)
    for _ in range(epochs):
        rng.shuffle(order)
        for start in range(0, len(order), minibatch):
            chunk = order[start:start + minibatch]
            pg_losses, vf_losses, entropies, kls = [], [], [], []
            for j in chunk:
                s, rows, idx, old_lp, _, ret = batch[j]
                logits, val = model(s, rows)
                log_probs = logits.log_softmax(-1)
                probs = log_probs.exp()
                new_lp = log_probs[idx]
                ratio = (new_lp - old_lp).clamp(-20.0, 20.0).exp()
                adv = advs[j]
                pg_losses.append(-torch.min(ratio * adv, ratio.clamp(1 - clip_eps, 1 + clip_eps) * adv))
                vf_losses.append(F.mse_loss(val, torch.tensor(ret, dtype=torch.float32)))
                entropies.append(-(probs * log_probs).sum())
                kls.append(((ratio - 1) - (new_lp - old_lp)).detach())
            pg = torch.stack(pg_losses).mean()
            vf = torch.stack(vf_losses).mean()
            ent = torch.stack(entropies).mean()
            kl = float(torch.stack(kls).mean().detach())
            loss = pg + vf_coef * vf - ent_coef * ent
            optimizer.zero_grad()
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 0.5)
            optimizer.step()
            metrics["pg_loss"] += float(pg.detach())
            metrics["vf_loss"] += float(vf.detach())
            metrics["entropy"] += float(ent.detach())
            metrics["approx_kl"] += kl
            metrics["updates"] += 1
            if kl > max_kl:
                return _avg_metrics(metrics)
    return _avg_metrics(metrics)


def _avg_metrics(m):
    n = max(m.pop("updates"), 1)
    return {k: round(v / n, 5) for k, v in m.items()}


def evaluate(state_dict, max_steps, workers, greedy=True):
    with ThreadPoolExecutor(workers) as pool:
        futs = [pool.submit(collect_episode, state_dict, seed, i, max_steps, False, greedy)
                for i, seed in enumerate(EVAL_SEEDS)]
        results = [f.result() for f in futs]
    ok = [r for r in results if r[5] is None]
    faults = Counter(r[5] for r in results if r[5] is not None)
    return dict(
        eval_ok=len(ok),
        eval_mean_depth=round(sum(r[1] for r in ok) / max(len(ok), 1), 2),
        eval_mean_return=round(sum(r[2] for r in ok) / max(len(ok), 1), 3),
        eval_defeats=sum(r[3]["defeats"] for r in ok),
        eval_budget=sum(r[3]["budget"] for r in ok),
        eval_wins=sum(r[3]["won"] for r in ok),
        eval_faults=dict(faults),
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=Path("checkpoints/playbook_ppo.pt"))
    parser.add_argument("--log", type=Path, default=Path("checkpoints/playbook_ppo.jsonl"))
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--updates", type=int, default=8)
    parser.add_argument("--episodes-per-update", type=int, default=4)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--max-steps", type=int, default=400)
    parser.add_argument("--epochs", type=int, default=4)
    parser.add_argument("--lr", type=float, default=3e-4)
    parser.add_argument("--ent-coef", type=float, default=0.0)
    parser.add_argument("--seed", type=int, default=314)
    parser.add_argument("--sparse-only", action="store_true")
    parser.add_argument("--eval-every", type=int, default=0)
    args = parser.parse_args()

    torch.set_num_threads(1)
    torch.manual_seed(args.seed)
    rng = random.Random(args.seed)
    model = ActorCritic()
    if args.resume and args.out.exists():
        model.load_state_dict(extend_v8(torch.load(args.out, map_location="cpu", weights_only=True)))
    optimizer = torch.optim.Adam(model.parameters(), lr=args.lr)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.log.parent.mkdir(parents=True, exist_ok=True)

    best_score = None
    best_path = args.out.with_name(args.out.stem + "_best" + args.out.suffix)
    for upd in range(1, args.updates + 1):
        started = perf_counter()
        snapshot = {k: v.detach().clone() for k, v in model.state_dict().items()}
        segments, depths, returns = [], [], []
        counts = Counter()
        faults = Counter()
        with ThreadPoolExecutor(args.workers) as pool:
            futs = [
                pool.submit(
                    collect_episode, snapshot, random_seed(rng),
                    upd * 1000 + i, args.max_steps, args.sparse_only, False,
                )
                for i in range(args.episodes_per_update)
            ]
            for fut in futs:
                trans, depth, ret, stats, boot, err = fut.result()
                if err is not None:
                    faults[err] += 1
                    continue
                if trans:
                    segments.append((trans, boot))
                    depths.append(depth)
                    returns.append(ret)
                    counts.update(stats)
        elapsed = perf_counter() - started
        top_acts = {k[4:]: v for k, v in counts.most_common() if k.startswith("act:")}
        row = dict(
            update=upd,
            episodes=len(segments),
            steps=counts["steps"],
            steps_per_s=round(counts["steps"] / max(elapsed, 1e-6), 2),
            mean_depth=round(sum(depths) / max(len(depths), 1), 2),
            max_depth=max(depths, default=0),
            mean_return=round(sum(returns) / max(len(returns), 1), 3),
            defeats=counts["defeats"],
            wins=counts["won"],
            losses=counts["lost"],
            budget=counts["budget"],
            top_actions=dict(list(top_acts.items())[:8]),
            faults=dict(faults),
        )
        if segments:
            batch = compute_gae(segments)
            row.update(ppo_update(model, optimizer, batch, epochs=args.epochs, ent_coef=args.ent_coef, rng=rng))
        torch.save(model.state_dict(), args.out)
        if args.eval_every and upd % args.eval_every == 0:
            eval_sd = {k: v.detach().clone() for k, v in model.state_dict().items()}
            ev = evaluate(eval_sd, args.max_steps, args.workers)
            row.update(ev)
            score = (ev["eval_wins"], ev["eval_mean_depth"], ev["eval_defeats"])
            if ev["eval_ok"] == len(EVAL_SEEDS) and (best_score is None or score > best_score):
                best_score = score
                torch.save(eval_sd, best_path)
                row["saved_best"] = True
        line = json.dumps(row)
        print(line, flush=True)
        with args.log.open("a", encoding="utf-8") as fh:
            fh.write(line + "\n")


if __name__ == "__main__":
    main()
