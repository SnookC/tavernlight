"""A few class features at their proper levels. The rest are in test_class_levels.py."""

from __future__ import annotations

import json

from dndllm26.db.models import Character, Combatant
from dndllm26.game.class_fights import carried_in
from dndllm26.game.combat import dragon_breath
from dndllm26.game.saves import dex_save_profile


class Rolls:
    def __init__(self, *values: int) -> None:
        self.values = list(values)

    def randint(self, _low: int, _high: int) -> int:
        return self.values.pop(0)


def test_indomitable_rolls_a_failed_save_again_once_a_day() -> None:
    fighter = Character(campaign_id=1, name="F", ancestry="Human", character_class="Fighter",
                        level=9, dexterity=10)  # fmt: skip
    profile = dex_save_profile(fighter, aura=0)
    assert profile["reroll"] is False
    hero = Combatant(
        encounter_id=1, name="Hero", side="party", initiative=1, max_hp=160, current_hp=160,
        armor_class=14, lane="front", resources_json=json.dumps({"dex_save": profile, **carried_in(fighter)}),
    )  # fmt: skip
    dragon = Combatant(
        encounter_id=1, name="Dragon", side="enemy", initiative=1, max_hp=150, current_hp=150,
        armor_class=18, resources_json=json.dumps({"enemy_key": "young_dragon"}),
    )  # fmt: skip
    events: list[str] = []
    # fails with 3, then 8 and the fighter's level make the 17: half of 48
    dragon_breath(dragon, [hero], events, dice=Rolls(3, 8, *[3] * 16))
    assert hero.current_hp == 160 - 24 and any("Indomitable" in e for e in events)
    dragon.resources_json = json.dumps({"enemy_key": "young_dragon"})
    dragon_breath(dragon, [hero], [], dice=Rolls(3, *[3] * 16))  # used up: fails, full damage
    assert hero.current_hp == 160 - 24 - 48


def test_flurry_is_two_martial_arts_strikes_and_a_bonus_action() -> None:
    from dndllm26.game.combat import BONUS_ACTIONS, flurry_formula

    assert "flurry_of_blows" in BONUS_ACTIONS
    assert flurry_formula(1, 3) == "2d6+6"
    assert flurry_formula(5, 4) == "2d8+8"
    assert flurry_formula(11, 2) == "3d10+6"
    assert flurry_formula(3, -1) == "2d6"


def test_divine_smite_burns_the_undead_more() -> None:
    from dndllm26.game.spell_effects import smite_dice

    def foe(key: str) -> Combatant:
        return Combatant(
            encounter_id=1, name=key, side="enemy", max_hp=9, current_hp=9, armor_class=10,
            resources_json=json.dumps({"enemy_key": key}),
        )  # fmt: skip

    assert smite_dice("divine_smite", foe("bandit"), 0) == "2d8"
    assert smite_dice("divine_smite", foe("zombie"), 1) == "4d8"


def test_rage_grows_at_nine_and_the_shield_spell_gives_five() -> None:
    from dndllm26.game.combat import _effective_defense, rage_damage

    assert rage_damage(8) == 2 and rage_damage(9) == 3
    hero = Combatant(encounter_id=1, name="W", side="party", initiative=1, max_hp=9, current_hp=9,
                     armor_class=12, conditions_json='["shielded"]')  # fmt: skip
    assert _effective_defense(hero) == 17
