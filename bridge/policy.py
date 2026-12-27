"""Masked actor-critic over public candidate descriptors. No seed or private game objects."""
from collections import Counter, deque
from hashlib import sha256
from pathlib import Path
import io

import torch
from torch import nn

from .explore import neighbors
from .combat import distance


# Reconciled Lv 2-30 purchase order matching config/rogue_build.json (29 ranks, no alterations).
TALENT_ORDER = (
    ("SUCKER_PUNCH", 1),
    ("CACHED_RATIONS", 2),
    ("PROTECTIVE_SHADOWS", 2),
    ("MYSTICAL_MEAL", 1),
    ("SILENT_STEPS", 2),
    ("INSCRIBED_STEALTH", 2),
    ("WIDE_SEARCH", 1),
    ("ENHANCED_LETHALITY", 3),
    ("ASSASSINS_REACH", 3),
    ("ENHANCED_RINGS", 2),
    ("HASTY_RETREAT", 4),
    ("BODY_REPLACEMENT", 2),
    ("HEROIC_ENERGY", 4),
)

FAST_ENEMIES = ("crab", "bat")
RANGED_ENEMIES = ("dm-100", "shaman", "warlock", "scorpio", "evil eye", "guard",
                  "trickster", "bright fist", "dark fist", "sentry")
DANGER_EFFECTS = ("bleed", "ooze", "poison", "burn", "corros", "degrad",
                  "crippl", "blind", "weak", "root")
WATER_RELIEF = ("ooze", "burn")
GOOD_GEAR = ("assassin", "glaive", "scythe", "greataxe", "greatsword",
             "runic", "dirk", "plate", "scale")
GOOD_SHOP = ("holder", "bandolier", "holster", "healing", "ankh",
             "augmentation", "identify", "magic mapping", "remove curse")
STATE_DIM = 48

# Initial, trainable logit biases informed by the v4.0.3 guides. No script overrides sampling.
PRIOR = dict(MOVE=0., OPEN_DOOR=0., SEARCH=-5., WAIT=-4., ATTACK=7., PICK_UP=6.,
             OPEN_CHEST=6., DESCEND=7., ASCEND=-10., UNLOCK=5., EQUIP=1., UNEQUIP=-10.,
             IDENTIFY=4., USE_ITEM=2., CLOAK_ON=-3., CLOAK_OFF=-5., PREPARED_STRIKE=6.,
             SMOKE_BOMB=-3., LIGHT_TORCH=1., WEAR_MASK=8., WEAR_CROWN=8.,
             UPGRADE_TALENT=8., BOOST_TALENT_TIER=5., END_AMULET=10., AMULET_EXIT=10.,
             THROW=3., ZAP=3., UPGRADE=6., BUY=4., ranged=3., valuable=2.,
             frontier=4., loot=5., exit=3., repeated=-3., fresh=1., hold=6.,
             exposed=-3., ambush=4., urgent=12., wasted=-6., wounded=2., blocked=-16.,
             hazard=-7., cover=3., wait_fast_trap=-6., wait_prep=6., ambush_prep=3.,
             pylon_target=6., invuln_boss=-6., weapon_bad=-5., gear_better=6.,
             eat_smart=4., eat_early=-4., torch_dark=5., talent_next=6., boost_t4=6.,
             shop_good=4., cloak_save=2.)
GUIDE = dict(fast_gap=5., retreat_through=3., crowd_entry=-3., pump_escape=8.,
             pump_exposure=-6., dry_lure=2., knife_opener=2.)
NAMES = (*PRIOR, *GUIDE)


def extend_v8(weights, guided=False):
    """Append trainable rows without disturbing v8 logits during control evaluation."""
    if weights["actor.bias"].numel() != len(PRIOR):
        return weights
    bias = torch.tensor(list(GUIDE.values())) if guided else torch.zeros(len(GUIDE))
    return {**weights, "actor.bias": torch.cat((weights["actor.bias"], bias)),
            "actor.weight": nn.functional.pad(weights["actor.weight"], (0, 0, 0, len(GUIDE)))}


class ActorCritic(nn.Module):
    def __init__(self):
        super().__init__()
        self.encoder = nn.Sequential(nn.Linear(STATE_DIM, 64), nn.Tanh())
        self.actor = nn.Linear(64, len(NAMES))
        self.critic = nn.Linear(64, 1)
        with torch.no_grad():
            self.actor.bias.copy_(torch.tensor([*PRIOR.values(), *GUIDE.values()]))
            self.actor.weight.mul_(0.1)

    def forward(self, state, candidates):
        hidden = self.encoder(state)
        logits = (self.actor(hidden).unsqueeze(-2) * candidates).sum(-1)
        return logits, self.critic(hidden).squeeze(-1)


def _has_any(text, terms):
    low = text.lower()
    return any(term in low for term in terms)


def _gear_score(item):
    if "damage" in item:
        return sum(item["damage"]) / 2.0
    if "absorption" in item:
        return sum(item["absorption"]) / 2.0
    return 0.0


def _next_talents(ranks):
    # First unfinished target per currently visible tier keeps tier pools independent.
    chosen = set()
    seen_tiers = {}
    for token, cap in TALENT_ORDER:
        if token not in ranks or ranks[token] >= cap:
            continue
        tier_key = (
            1 if token in ("SUCKER_PUNCH", "CACHED_RATIONS", "PROTECTIVE_SHADOWS")
            else 2 if token in ("MYSTICAL_MEAL", "SILENT_STEPS", "INSCRIBED_STEALTH", "WIDE_SEARCH")
            else 3 if token in ("ENHANCED_LETHALITY", "ASSASSINS_REACH", "ENHANCED_RINGS")
            else 4
        )
        if tier_key not in seen_tiers:
            seen_tiers[tier_key] = token
            chosen.add(token)
    return chosen


def encode(data, floor, visits, failed):
    obs = data["observation"]
    player, rogue = obs["player"], obs["rogue"]
    inv = obs["inventory"]
    here = tuple(player["cell"])
    max_hp = max(player["max_hp"], 1)
    hp = player["hp"] / max_hp
    floor_num = player["floor"]
    effects = [str(e).lower() for e in player.get("effects", ())]
    need_water = any(_has_any(e, WATER_RELIEF) for e in effects)
    enemies = [e for e in obs["entities"] if e["kind"] == "enemy"]
    nearest = min((distance(here, e["cell"]) for e in enemies), default=10)
    adj_enemies = sum(distance(here, e["cell"]) <= 1 for e in enemies)
    any_ranged = any(_has_any(e.get("label", ""), RANGED_ENEMIES) for e in enemies)
    any_fast = any(_has_any(e.get("label", ""), FAST_ENEMIES) for e in enemies)
    fast_at_2 = any(_has_any(e.get("label", ""), FAST_ENEMIES) and distance(here, e["cell"]) == 2
                    for e in enemies)
    cloak_cap = max(rogue.get("cloak_cap") or 0, 1)
    cloak_charge = rogue.get("cloak_charge") or 0
    cloak_active = bool(rogue.get("cloak_active"))
    cloak_ticks = rogue.get("cloak_ticks") or 0
    invisible = bool(rogue["invisible"])
    invis_turns = rogue.get("invisibility_turns") or 0
    prep_stage = rogue.get("preparation_stage") or 0
    prep_turns = rogue.get("prepared_turns") or 0
    vision_effects = obs.get("vision", {}).get("effects", {})
    vision_dist = obs.get("vision", {}).get("view_distance", 8)
    vis_tiles = {tuple(t["cell"]): t for t in obs.get("cells", ()) if t.get("visible")}
    here_tile = vis_tiles.get(here, {})
    under_water = here_tile.get("terrain") == "water"
    under_hazard = bool(here_tile.get("hazards")) or here_tile.get("terrain") == "trap"
    inv_items = inv["items"]
    worn = {i["slot"]: i for i in inv_items if i.get("slot") not in (None, "bag")}
    nearest_foe = min(enemies, key=lambda e: distance(here, e["cell"]), default=None)
    worn_w = worn.get("weapon")
    worn_a = worn.get("armor")
    healing_cnt = sum(i.get("count", 1) for i in inv_items if i.get("use") == "healing")
    food_cnt = sum(i.get("count", 1) for i in inv_items
                   if i.get("use") in ("ration", "small_ration", "supply_ration", "pasty", "food"))
    sou_cnt = sum(i.get("count", 1) for i in inv_items if i.get("use") == "upgrade")
    pos_cnt = sum(i.get("count", 1) for i in inv_items if i.get("use") == "strength")
    ranged_cnt = sum(i.get("count", 1) for i in inv_items
                     if i.get("category") == "missile" or i.get("zap"))
    dew_cnt = sum(i.get("drops", 0) for i in inv_items)

    state = [
        hp,
        player["shield"] / max_hp,
        player["level"] / 30,
        floor_num / 26,
        player.get("xp", 0) / max(player.get("next_level_xp", 1), 1),
        (player.get("strength", 10) - 10) / 10,
        float(player["hunger"] == "starving"),
        float(player["hunger"] == "hungry"),
        float(bool(player.get("healing"))),
        float(bool(player.get("rooted"))),
        float(bool(player.get("charmed"))),
        float(any(_has_any(e, DANGER_EFFECTS) for e in effects)),
        min(nearest, 10) / 10,
        min(len(enemies), 5) / 5,
        min(adj_enemies, 4) / 4,
        float(any_ranged),
        float(any_fast),
        min(cloak_charge / cloak_cap, 1.0),
        (rogue.get("cloak_cap") or 0) / 10,
        float(cloak_active),
        min(cloak_ticks, 12) / 12,
        float(invisible),
        min(invis_turns, 10) / 10,
        prep_stage / 4,
        min(prep_turns, 9) / 9,
        (rogue.get("smoke_charge") or 0) / 100,
        min(inv.get("gold", 0), 2000) / 2000,
        min(inv.get("keys", 0), 5) / 5,
        min(inv.get("free_slots", 0), 20) / 20,
        min(inv.get("energy", 0), 30) / 30,
        float(under_water),
        min(vision_dist, 8) / 8,
        # Nearest enemy, equipped gear, and identified supply counts (strictly public).
        min(nearest, 10) / 10 if nearest_foe else 1.0,
        (nearest_foe.get("health_bar", 4) / 4) if nearest_foe else 0.0,
        float(_has_any(nearest_foe.get("label", ""), FAST_ENEMIES)) if nearest_foe else 0.0,
        float(_has_any(nearest_foe.get("label", ""), RANGED_ENEMIES)) if nearest_foe else 0.0,
        float(worn_w is not None),
        min(_gear_score(worn_w), 40.0) / 40.0 if worn_w else 0.0,
        (worn_w.get("tier", 0) / 5.0) if worn_w else 0.0,
        float(worn_a is not None),
        min(_gear_score(worn_a), 20.0) / 20.0 if worn_a else 0.0,
        (worn_a.get("tier", 0) / 5.0) if worn_a else 0.0,
        min(healing_cnt, 5) / 5.0,
        min(food_cnt, 5) / 5.0,
        min(sou_cnt, 5) / 5.0,
        min(pos_cnt, 5) / 5.0,
        min(ranged_cnt, 10) / 10.0,
        min(dew_cnt, 20) / 20.0,
    ]
    actions = [a for a, ok in zip(data["candidates"], data["mask"], strict=True) if ok]
    steps = {tuple(a["params"]["cell"]) for a in actions if a["id"] in ("MOVE", "OPEN_DOOR")}
    # Compute shortest public routes to distinct goals. Offer every enabled action to the actor.
    routes = {}
    queue = deque([(here, None)])
    seen = {here}
    while queue and len(routes) < 3:
        cell, first = queue.popleft()
        for point in neighbors(cell):
            tile = floor.tiles.get(point)
            if tile is None:
                if cell not in floor.visited:
                    routes.setdefault("frontier", first)
                continue
            if tile.terrain == "stairs_down":
                routes.setdefault("exit", first)
            vt = vis_tiles.get(point)
            if point in floor.items and floor.items[point].kind not in ("item", "other") and not (vt and "sale" in vt):
                routes.setdefault("loot", first)
            if point in seen or not floor.traversable(point) or (cell == here and point not in steps):
                continue
            seen.add(point)
            queue.append((point, first or point))
    items = {i["handle"]: i for i in inv_items}
    ranks = player.get("talents", {})
    next_talents = _next_talents(ranks)
    enemies_by_handle = {e["handle"]: e for e in enemies}
    charging = [e["cell"] for e in enemies if e.get("type") == "goo" and e.get("pump_warning")
                and distance(here, e["cell"]) <= 2]
    fast_gap = nearest == 3 and any(distance(here, e["cell"]) == 3 and
                                  _has_any(e.get("label", ""), FAST_ENEMIES) for e in enemies)
    door_adj = lambda pt: any(vis_tiles.get(n, {}).get("terrain") in ("door", "high_grass")
                              for n in neighbors(pt))
    rows = []
    for action in actions:
        kind, params = action["id"], action["params"]
        target = tuple(params.get("cell", here))
        tile = vis_tiles.get(target, {})
        item_info = items.get(params.get("item"))
        tgt_info = items.get(params.get("target"))
        fkey = (
            here, kind, None if kind == "ZAP" else target,
            (item_info["category"], item_info["label"]) if item_info else None,
            (tgt_info["category"], tgt_info["label"]) if tgt_info else None,
        )
        features = {kind: 1., "blocked": fkey in failed}
        features["pump_exposure"] = bool(charging) and kind in ("ATTACK", "WAIT", "THROW", "ZAP")
        features["pump_escape"] = bool(charging) and kind == "CLOAK_ON"
        features["fast_gap"] = fast_gap and kind == "WAIT" and not any_ranged
        if kind in ("THROW", "ZAP"):
            category = items[params["item"]]["category"]
            features["knife_opener"] = invisible and distance(here, target) > 1 and (
                "throwing knife" in items[params["item"]].get("label", "").lower())
            features["ranged"] = distance(here, target) > 1 and category in ("missile", "wand")
            features["wasted"] = category in ("seed", "stone", "potion") and nearest <= 2
            foe = enemies_by_handle.get(params.get("entity"))
            if foe:
                features["pylon_target"] = foe.get("type") == "pylon" and bool(foe.get("active"))
        if kind in ("UPGRADE", "EQUIP"):
            gear = items[params.get("target", params["item"])]
            g_label = gear.get("label", "")
            g_cat = gear.get("category")
            is_flail = "flail" in g_label.lower()
            features["weapon_bad"] = is_flail
            features["valuable"] = (not is_flail) and (
                gear.get("tier", 0) >= 3 or _has_any(g_label, GOOD_GEAR)
            )
            if kind == "EQUIP":
                if g_cat in ("weapon", "armor"):
                    current = worn.get(g_cat)
                    features["gear_better"] = (not is_flail) and (
                        current is None or _gear_score(gear) > _gear_score(current)
                    )
                elif g_cat == "ring":
                    features["gear_better"] = "ring" not in worn or "misc" not in worn
        if kind in ("MOVE", "OPEN_DOOR"):
            is_hazard = tile.get("terrain") == "trap" or bool(tile.get("hazards"))
            t_terr = tile.get("terrain")
            # Cover is a positioning opportunity. Enemy awareness is never available here.
            melee_close = any(distance(here, e["cell"]) <= 2 for e in enemies)
            goo_on_water = any(
                e.get("type") == "goo" and vis_tiles.get(tuple(e["cell"]), {}).get("terrain") == "water"
                for e in enemies
            )
            lure_step = (
                (melee_close and t_terr in ("door", "high_grass") and here_tile.get("terrain") not in ("door", "high_grass"))
                or (goo_on_water and t_terr != "water" and any(distance(target, e["cell"]) >= 2 for e in enemies if e.get("type") == "goo"))
            )
            features.update({goal: step == target for goal, step in routes.items()})
            separation = min((distance(target, e["cell"]) for e in enemies), default=10)
            features["retreat_through"] = (nearest <= 2 and separation > nearest and not is_hazard
                and here_tile.get("terrain") in ("open_door", "high_grass", "furrowed_grass"))
            features["crowd_entry"] = sum(distance(target, e["cell"]) <= 1 for e in enemies) > max(1, adj_enemies)
            features["pump_escape"] = bool(charging) and not is_hazard and all(
                distance(target, pos) > distance(here, pos) for pos in charging)
            features["dry_lure"] = goo_on_water and t_terr != "water" and separation > nearest and not is_hazard
            features.update(
                repeated=min(50, visits[target]) / 10.0,
                fresh=target not in floor.visited,
                exposed=min(4, sum(distance(target, e["cell"]) <= 1 for e in enemies)) / 4.0,
                hazard=is_hazard,
                cover=(not is_hazard) and (
                    under_hazard
                    or (need_water and t_terr == "water")
                    or (any_ranged and door_adj(target))
                    or lure_step
                ),
            )
        if kind in ("ATTACK", "PREPARED_STRIKE"):
            foe = enemies_by_handle[params["entity"]]
            f_effects = " ".join(str(e) for e in foe.get("effects", ())).lower()
            f_type = foe.get("type", "")
            in_ambush = here_tile.get("terrain") in ("door", "open_door", "high_grass")
            features["wounded"] = 1 - foe.get("health_bar", 4) / 4
            features["ambush_prep"] = (invisible or in_ambush or door_adj(here)) and "focus" not in f_effects
            features["pylon_target"] = f_type == "pylon" and bool(foe.get("active"))
            features["invuln_boss"] = (
                (f_type == "dm_300" and bool(foe.get("supercharged")))
                or (f_type == "pylon" and not foe.get("active", True))
                or "focus" in f_effects
                or _has_any(f_effects, ("charging", "deathgaze", "pump"))
            )
        if kind == "SMOKE_BOMB":
            features["hazard"] = tile.get("terrain") == "trap" or bool(tile.get("hazards"))
            features["cover"] = not features["hazard"] and (under_hazard or nearest <= 2 or any_ranged)
        if kind == "CLOAK_ON":
            features["ambush"] = (nearest <= 2 or any_ranged or hp < 0.55) and not invisible
            features["cloak_save"] = cloak_charge >= cloak_cap and cloak_cap >= 3 and nearest <= 4
        if kind == "WAIT":
            features["hold"] = nearest == 2 and not fast_at_2
            features["wait_fast_trap"] = fast_at_2
            # Safe Preparation build: keep at least 1 turn of invisibility before expiring.
            features["wait_prep"] = (
                invisible and bool(enemies) and 0 < prep_stage < 4
                and (invis_turns >= 2 or (cloak_active and cloak_charge > 0))
            )
            if not features["hold"] and not features["wait_prep"]:
                features["repeated"] = min(10, visits[here]) / 2.0
        if kind == "USE_ITEM":
            item = items[params["item"]]
            use = item.get("use")
            if use in ("ration", "small_ration", "supply_ration", "pasty", "food"):
                is_battery = (
                    (use == "supply_ration" or "supply" in item.get("label", "").lower())
                    and ranks.get("MYSTICAL_MEAL", 0) >= 1 and cloak_charge < cloak_cap
                )
                features["eat_smart"] = (player["hunger"] == "starving" and hp <= 0.6) or is_battery
                features["eat_early"] = (not is_battery) and (
                    player["hunger"] in ("normal", "hungry") or hp > 0.75
                )
                features["urgent"] = player["hunger"] == "starving" and hp <= 0.45
            elif use == "magic_mapping":
                features["urgent"] = floor_num >= 21 and len(floor.visited) <= 10
                features["wasted"] = floor_num < 21
            elif use == "invisibility":
                features["ambush"] = bool(enemies) and (hp <= 0.45 or any_ranged or len(enemies) >= 2)
                features["wasted"] = not enemies
            elif use == "haste":
                features["urgent"] = bool(enemies) and (hp <= 0.45 or floor_num == 15)
                features["wasted"] = not enemies
            elif use == "purity":
                bad_gas = any(_has_any(e, ("poison", "corros", "ooze", "burn", "gas")) for e in effects)
                features["urgent"] = bad_gas or player["hunger"] == "starving"
                features["wasted"] = not bad_gas and player["hunger"] != "starving"
            else:
                features["urgent"] = (use in ("healing", "dew") and hp <= 0.45) or (use == "strength" and not enemies)
                features["wasted"] = use in ("healing", "dew") and hp > 0.65
        if kind in ("SEARCH", "UNEQUIP"):
            # Avoid repeating search or Dagger unequip toggles on already-revisited tiles.
            features["repeated"] = min(10, visits[here]) / 2.0
        if kind == "LIGHT_TORCH":
            features["torch_dark"] = floor_num >= 21 and "light" not in vision_effects
        if kind == "UPGRADE_TALENT":
            features["talent_next"] = params.get("talent") in next_talents
        if kind == "BOOST_TALENT_TIER":
            features["boost_t4"] = params.get("tier") == 4
        if kind == "BUY":
            sale = tile.get("sale", {})
            s_label = sale.get("label", "")
            features["shop_good"] = (
                bool(sale.get("bag"))
                or _has_any(s_label, GOOD_SHOP)
                or (floor_num >= 19 and "torch" in s_label.lower())
            )
        rows.append([features.get(name, 0.) for name in NAMES])
    return torch.tensor(state), torch.tensor(rows), actions


class Player:
    def __init__(self, checkpoint, sample_seed, greedy=False):
        raw = Path(checkpoint).read_bytes()
        self.digest = sha256(raw).hexdigest()
        self.model = ActorCritic()
        self.model.load_state_dict(extend_v8(torch.load(io.BytesIO(raw), map_location="cpu", weights_only=True)))
        self.model.eval()
        self.generator = torch.Generator().manual_seed(sample_seed)
        self.greedy = greedy
        self.visits = Counter()
        self.failed = set()
        self.floor = None

    @torch.no_grad()
    def decide(self, data, floor):
        if floor is not self.floor:
            self.floor = floor
            self.visits.clear()
            self.failed.clear()
        state, rows, actions = encode(data, floor, self.visits, self.failed)
        logits, value = self.model(state, rows)
        index = int(logits.argmax()) if self.greedy else int(
            torch.multinomial(logits.softmax(-1), 1, generator=self.generator)
        )
        action = actions[index]
        self.visits[tuple(data["observation"]["player"]["cell"])] += 1
        return action, (state, rows, index, logits.log_softmax(-1)[index], value)
