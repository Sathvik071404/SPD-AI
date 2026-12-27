"""Masked actor-critic over public candidate descriptors. No seed or private game objects."""
from collections import Counter, deque
from hashlib import sha256
from pathlib import Path
import io

import torch
from torch import nn

from .explore import neighbors
from .combat import distance


# Initial, trainable logit biases. No script can override sampled actions.
PRIOR = dict(MOVE=0., OPEN_DOOR=1., SEARCH=-2., WAIT=-2., ATTACK=7., PICK_UP=4.,
             OPEN_CHEST=4., DESCEND=8., ASCEND=-6., UNLOCK=5., EQUIP=-2., UNEQUIP=-8.,
             IDENTIFY=3., USE_ITEM=2., CLOAK_ON=-3., CLOAK_OFF=-5., PREPARED_STRIKE=6.,
             SMOKE_BOMB=-3., LIGHT_TORCH=1., WEAR_MASK=8., WEAR_CROWN=8.,
             UPGRADE_TALENT=8., BOOST_TALENT_TIER=5., END_AMULET=10., AMULET_EXIT=10.,
             THROW=3., ZAP=3., UPGRADE=3., ranged=3., valuable=2.,
             frontier=4., loot=4., exit=3., repeated=-1., fresh=1., hold=4.,
             exposed=-3., ambush=4., urgent=8., wasted=-6., wounded=2., blocked=-8.)
NAMES = tuple(PRIOR)


class ActorCritic(nn.Module):
    def __init__(self):
        super().__init__()
        self.encoder = nn.Sequential(nn.Linear(10, 32), nn.Tanh())
        self.actor = nn.Linear(32, len(NAMES))
        self.critic = nn.Linear(32, 1)
        with torch.no_grad():
            self.actor.bias.copy_(torch.tensor(list(PRIOR.values())))
            self.actor.weight.mul_(0.1)

    def forward(self, state, candidates):
        hidden = self.encoder(state)
        logits = (self.actor(hidden).unsqueeze(-2) * candidates).sum(-1)
        return logits, self.critic(hidden).squeeze(-1)


def encode(data, floor, visits, failed):
    obs = data["observation"]
    player, rogue = obs["player"], obs["rogue"]
    here = tuple(player["cell"])
    hp = player["hp"] / player["max_hp"]
    enemies = [e for e in obs["entities"] if e["kind"] == "enemy"]
    nearest = min((distance(here, e["cell"]) for e in enemies), default=10)
    state = [hp, player["shield"]/20, player["level"]/30, player["floor"]/26,
             player["hunger"] == "starving", player["hunger"] == "hungry", nearest/10,
             len(enemies)/5, rogue.get("cloak_charge", 0)/10, rogue["invisible"]]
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
            if point in floor.items and floor.items[point].kind not in ("item", "other"):
                routes.setdefault("loot", first)
            if point in seen or not floor.traversable(point) or (cell == here and point not in steps):
                continue
            seen.add(point)
            queue.append((point, first or point))
    items = {i["handle"]: i for i in obs["inventory"]["items"]}
    rows = []
    for action in actions:
        kind, params = action["id"], action["params"]
        target = tuple(params.get("cell", here))
        features = {kind: 1., "blocked": (here, kind, target) in failed}
        if kind in ("THROW", "ZAP"):
            category = items[params["item"]]["category"]
            features["ranged"] = distance(here, target) > 1 and category in ("missile", "wand")
            features["wasted"] = category in ("seed", "stone", "potion") and nearest <= 2
        if kind in ("UPGRADE", "EQUIP"):
            gear = items[params.get("target", params["item"])]
            features["valuable"] = gear.get("tier", 0) >= 3
        if kind in ("MOVE", "OPEN_DOOR"):
            features.update({goal: step == target for goal, step in routes.items()})
            features.update(repeated=min(6, visits[target]), fresh=target not in floor.visited,
                            exposed=sum(distance(target, e["cell"]) <= 1 for e in enemies))
        if kind == "ATTACK":
            foe = next(e for e in enemies if e["handle"] == params["entity"])
            features["wounded"] = 1 - foe.get("health_bar", 4)/4
        if kind == "CLOAK_ON":
            features["ambush"] = nearest <= 2 and not rogue["invisible"]
        if kind == "WAIT":
            features["hold"] = nearest == 2
        if kind == "USE_ITEM":
            use = items[params["item"]].get("use")
            features["urgent"] = player["hunger"] == "starving" or hp < .4
            features["wasted"] = use in ("healing", "dew") and hp > .6
        rows.append([features.get(name, 0.) for name in NAMES])
    return torch.tensor(state), torch.tensor(rows), actions


class Player:
    def __init__(self, checkpoint, sample_seed):
        raw = Path(checkpoint).read_bytes()
        self.digest = sha256(raw).hexdigest()
        self.model = ActorCritic()
        self.model.load_state_dict(torch.load(io.BytesIO(raw), map_location="cpu", weights_only=True))
        self.model.eval()
        self.generator = torch.Generator().manual_seed(sample_seed)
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
        index = int(torch.multinomial(logits.softmax(-1), 1, generator=self.generator))
        action = actions[index]
        self.visits[tuple(data["observation"]["player"]["cell"])] += 1
        return action, (state, rows, index, logits.log_softmax(-1)[index], value)
