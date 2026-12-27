"""Checks for playbook-derived policy features, fixed talent order, and PPO math."""
from collections import Counter
import unittest

import torch

from bridge.client import fixed_build
from bridge.memory import FloorMemory
from bridge.policy import ActorCritic, NAMES, STATE_DIM, TALENT_ORDER, encode
from bridge.evolve import mutate_state, rank_candidates
from bridge.train import compute_gae, new_tracker, ppo_update, step_reward


def _obs(**overrides):
    base = dict(
        branch=0,
        revision=0,
        elapsed_ticks=0,
        player=dict(
            hp=10, max_hp=20, shield=0, level=2, floor=3, strength=11,
            xp=0, next_level_xp=10, hunger="starving", healing=False,
            rooted=False, charmed=False, effects=[], cell=[0, 0],
            talents=dict(SUCKER_PUNCH=0, CACHED_RATIONS=0, PROTECTIVE_SHADOWS=0),
        ),
        rogue=dict(invisible=False, cloak_active=False, cloak_charge=3, cloak_cap=3),
        vision=dict(view_distance=8),
        cells=[
            dict(cell=[0, 0], visible=True, terrain="floor", walkable=True),
            dict(cell=[1, 0], visible=True, terrain="trap", walkable=False, hazards=["fire"]),
            dict(cell=[2, 0], visible=True, terrain="floor", walkable=True),
            dict(cell=[0, 1], visible=True, terrain="water", walkable=True),
        ],
        entities=[dict(cell=[2, 0], kind="enemy", label="sewer crab", handle="r0_0",
                       distance=2, health_bar=4, effects=[])],
        inventory=dict(
            gold=200, keys=1, free_slots=10, energy=4,
            items=[
                dict(handle="i0_0", category="food", label="Ration of Food", use="ration", slot="bag"),
                dict(handle="i0_1", category="weapon", label="flail", tier=4, damage=[4, 35], slot="bag"),
                dict(handle="i0_2", category="weapon", label="assassin's blade", tier=4, damage=[4, 20], slot="bag"),
                dict(handle="i0_3", category="weapon", label="dagger", tier=1, damage=[1, 8], slot="weapon"),
            ],
        ),
    )
    base.update(overrides)
    return base


class PlaybookPolicyTrainTest(unittest.TestCase):
    def test_talent_order_matches_pinned_build(self):
        cfg = fixed_build()["talents"]
        expected = {}
        for tier in range(1, 5):
            for name, cap in cfg[f"tier_{tier}"].items():
                expected[name.replace("'", "").replace(" ", "_").upper()] = cap
        actual = {k: v for k, v in TALENT_ORDER}
        self.assertEqual(actual, expected)
        self.assertEqual(sum(actual.values()), 29)
        self.assertEqual(len(TALENT_ORDER), 13)

    def test_playbook_features(self):
        obs = _obs()
        cands = [
            dict(id="WAIT", params={}),
            dict(id="MOVE", params=dict(cell=[1, 0])),
            dict(id="USE_ITEM", params=dict(item="i0_0", verb="EAT")),
            dict(id="EQUIP", params=dict(item="i0_1")),
            dict(id="EQUIP", params=dict(item="i0_2")),
            dict(id="UPGRADE_TALENT", params=dict(tier=1, talent="SUCKER_PUNCH")),
            dict(id="UPGRADE_TALENT", params=dict(tier=1, talent="PROTECTIVE_SHADOWS")),
            dict(id="BOOST_TALENT_TIER", params=dict(item="i0_x", tier=4)),
        ]
        s, rows, _ = encode(dict(observation=obs, candidates=cands, mask=[True] * len(cands)),
                            FloorMemory(), Counter(), set())
        self.assertEqual(tuple(s.shape), (STATE_DIM,))
        self.assertEqual(tuple(rows.shape), (len(cands), len(NAMES)))
        idx = {n: i for i, n in enumerate(NAMES)}
        self.assertEqual(rows[0, idx["wait_fast_trap"]].item(), 1.0)
        self.assertEqual(rows[0, idx["hold"]].item(), 0.0)
        self.assertEqual(rows[1, idx["hazard"]].item(), 1.0)
        self.assertEqual(rows[2, idx["eat_smart"]].item(), 1.0)
        self.assertEqual(rows[3, idx["weapon_bad"]].item(), 1.0)
        self.assertEqual(rows[4, idx["gear_better"]].item(), 1.0)
        self.assertEqual(rows[5, idx["talent_next"]].item(), 1.0)
        self.assertEqual(rows[6, idx["talent_next"]].item(), 0.0)
        self.assertEqual(rows[7, idx["boost_t4"]].item(), 1.0)

    def test_reward_and_ppo_step(self):
        obs0 = _obs()
        obs1 = _obs()
        obs1["player"] = dict(obs0["player"], hp=15, strength=12, floor=4)
        prev = dict(phase="ready", result=None, observation=obs0)
        curr = dict(phase="ready", result=None, observation=obs1, defeated=True)
        tracker = new_tracker(obs0)
        r = step_reward(prev, curr, tracker)
        self.assertGreater(r, 0.1)
        # Strength drop + re-gain must not farm reward.
        obs_drop = _obs()
        obs_drop["player"] = dict(obs1["player"], strength=11)
        r_drop = step_reward(curr, dict(phase="ready", result=None, observation=obs_drop), tracker)
        curr_no_kill = dict(curr, defeated=False)
        r_back = step_reward(dict(phase="ready", result=None, observation=obs_drop), curr_no_kill, tracker)
        self.assertLessEqual(r_back, 0.0)
        self.assertLess(r_drop, 0.0)
        self.assertEqual(step_reward(prev, dict(phase="terminal", result="won"), tracker, sparse_only=True), 1.0)
        self.assertEqual(step_reward(prev, dict(phase="terminal", result="lost"), tracker, sparse_only=True), -1.0)

        model = ActorCritic()
        before = model.actor.weight.detach().clone()
        s, rows, _ = encode(dict(observation=obs0, candidates=[dict(id="WAIT", params={}),
                                                               dict(id="MOVE", params=dict(cell=[1, 0]))],
                                 mask=[True, True]), FloorMemory(), Counter(), set())
        with torch.no_grad():
            logits, val = model(s, rows)
            lp = logits.log_softmax(-1)
        segs = [([(s, rows, 0, float(lp[0]), float(val), 0.5, True),
                  (s, rows, 1, float(lp[1]), float(val), -0.5, False)], 0.1)]
        batch = compute_gae(segs)
        metrics = ppo_update(model, torch.optim.Adam(model.parameters(), lr=1e-2), batch, epochs=2, minibatch=2)
        self.assertIn("approx_kl", metrics)
        self.assertFalse(torch.equal(before, model.actor.weight))

    def test_mutate_and_rank(self):
        model = ActorCritic()
        gen = torch.Generator().manual_seed(7)
        child = mutate_state(model.state_dict(), 0.05, gen)
        self.assertFalse(torch.equal(model.state_dict()["actor.weight"], child["actor.weight"]))
        self.assertEqual(model.state_dict()["actor.weight"].shape, child["actor.weight"].shape)
        cands = [
            dict(id="faulted", valid=0, mean_return=99.0, mean_depth=9, defeats=9, losses=0),
            dict(id="partial", valid=1, mean_return=5.0, mean_depth=5.0, defeats=20, losses=0),
            dict(id="weak", valid=3, mean_return=-0.5, mean_depth=1.5, defeats=3, losses=2),
            dict(id="best", valid=3, mean_return=0.2, mean_depth=2.5, defeats=8, losses=1),
        ]
        ranked = rank_candidates(cands, expected_matches=3)
        self.assertEqual([c["id"] for c in ranked], ["best", "weak", "partial"])
