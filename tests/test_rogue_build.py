"""Pin the requested build independently of the game's available talents."""

import json
from pathlib import Path
import unittest


BUILD = Path(__file__).resolve().parents[1] / "config" / "rogue_build.json"
EXPECTED = {
    "tier_1": {"Protective Shadows": 2, "Sucker Punch": 1, "Cached Rations": 2},
    "tier_2": {"Mystical Meal": 1, "Inscribed Stealth": 2, "Wide Search": 1, "Silent Steps": 2},
    "tier_3": {"Enhanced Lethality": 3, "Assassin's Reach": 3, "Enhanced Rings": 2},
    "tier_4": {"Hasty Retreat": 4, "Body Replacement": 2, "Heroic Energy": 4},
}


def unique_keys(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate JSON key in Rogue build")
    return result


class RogueBuildTest(unittest.TestCase):
    def setUp(self):
        self.build = json.loads(BUILD.read_text(encoding="utf-8"), object_pairs_hook=unique_keys)

    def test_only_fixed_character(self):
        metadata = {
            "config_version": 1,
            "game_version": "4.0.3",
            "game_version_code": 932,
            "class": "Rogue",
            "subclass": "Assassin",
            "armor_ability": "Smoke Bomb",
        }
        self.assertEqual(set(self.build), set(metadata) | {
            "talents", "total_allocated_ranks", "unlock_requirements"
        })
        for key, value in metadata.items():
            self.assertIs(type(self.build[key]), type(value))
            self.assertEqual(self.build[key], value)

    def test_exact_talents_and_ranks(self):
        self.assertEqual(self.build["talents"], EXPECTED)
        for tier in self.build["talents"].values():
            for rank in tier.values():
                self.assertIs(type(rank), int)

    def test_point_budget(self):
        totals = {k: sum(v.values()) for k, v in self.build["talents"].items()}
        self.assertEqual(totals, {"tier_1": 5, "tier_2": 6, "tier_3": 8, "tier_4": 10})
        self.assertEqual(sum(totals.values()), 29)
        self.assertIs(type(self.build["total_allocated_ranks"]), int)
        self.assertEqual(self.build["total_allocated_ranks"], 29)

    def test_progression_gates(self):
        self.assertEqual(self.build["unlock_requirements"], {
            "class_badge": "UNLOCK_ROGUE",
            "surprise_attacks_in_one_game": 10,
            "subclass_item": "Tengu's Mask",
            "armor_ability_item": "Dwarf King's Crown",
            "base_point_levels_inclusive": {
                "tier_1": [2, 6], "tier_2": [7, 12],
                "tier_3": [13, 20], "tier_4": [21, 30],
            },
        })
