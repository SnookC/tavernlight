"""Damage grows with level the 5e way, and an inspired natural 20 is still a critical hit."""

from __future__ import annotations

import pytest

from dndllm26.game.combat import attack_damage_formula, natural_d20


@pytest.mark.parametrize(
    ("action", "level", "expected"),
    [
        ("fire_bolt", 4, "1d10"),
        ("fire_bolt", 5, "2d10"),
        ("sacred_flame", 7, "2d8"),
        ("vicious_mockery", 5, "2d4"),
        ("sneak_attack", 1, "3d6"),  # on top of the 2d6 base given here
        ("sneak_attack", 5, "5d6"),
        ("sneak_attack", 9, "7d6"),
        ("magic_missile", 9, "3d4+3"),
    ],
)
def test_damage_dice_scale_with_level(action: str, level: int, expected: str) -> None:
    from dndllm26.game.catalog import COMBAT_ACTIONS

    assert attack_damage_formula(action, str(COMBAT_ACTIONS[action]["damage"]), level) == expected


def test_a_natural_twenty_counts_with_or_without_inspiration() -> None:
    assert natural_d20("1d20+5", [20]) == 20
    assert natural_d20("2d20kh1+5", [3, 20]) == 20
    assert natural_d20("2d6", [6, 6]) == 0


def test_the_strongest_mid_level_foes_cost_what_their_challenge_says() -> None:
    from dndllm26.game.combat import ENEMY_COSTS

    assert ENEMY_COSTS["vampire_spawn"] == ENEMY_COSTS["troll"]  # both CR 5 and both regenerate
    assert ENEMY_COSTS["ogre"] < ENEMY_COSTS["ettin"] < ENEMY_COSTS["troll"]
