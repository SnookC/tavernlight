"""Damage dice under feats and styles."""

from __future__ import annotations

from dndllm26.game.weapon_damage import Grip, weapon_roll
from tests.game.test_two_dice import Rolls

TWO = Grip("slashing", two_handed=True)
POINT = Grip("piercing")


def test_plain_damage_is_dice_and_bonus() -> None:
    assert weapon_roll("1d8+3", dice=Rolls(5)) == 8
    assert weapon_roll("2d6", dice=Rolls(5, 1)) == 6
    assert weapon_roll("1d6+2d6+4", dice=Rolls(1, 2, 3)) == 10


def test_a_critical_doubles_every_die_but_not_the_bonus() -> None:
    assert weapon_roll("1d8+3", critical=True, dice=Rolls(5, 6)) == 14
    assert weapon_roll("1d6+1d6+3", critical=True, dice=Rolls(1, 2, 3, 4)) == 13


def test_great_weapon_fighting_lifts_low_dice() -> None:
    style = "great_weapon_fighting"
    assert (
        weapon_roll("2d6+3", steady=style == "great_weapon_fighting", grip=TWO, dice=Rolls(1, 2))
        == 9
    )
    assert (
        weapon_roll(
            "2d6+3",
            steady=style == "great_weapon_fighting",
            grip=Grip("slashing"),
            dice=Rolls(1, 2),
        )
        == 6
    )


def test_a_savage_attacker_keeps_the_better_roll_once_a_turn() -> None:
    feats = ["savage_attacker"]
    assert weapon_roll("1d8+3", feats=feats, dice=Rolls(2, 7)) == 10
    assert weapon_roll("1d8+3", feats=feats, first=False, dice=Rolls(2)) == 5


def test_a_piercer_rerolls_a_poor_die_and_crits_harder() -> None:
    assert weapon_roll("1d8+3", feats=["piercer"], grip=POINT, dice=Rolls(2, 6)) == 9
    assert weapon_roll("1d8+3", feats=["piercer"], grip=POINT, dice=Rolls(7)) == 10
    assert weapon_roll("1d8+3", feats=["piercer"], grip=TWO, dice=Rolls(2)) == 5
    assert (
        weapon_roll("1d8", feats=["piercer"], grip=POINT, critical=True, dice=Rolls(5, 6, 7)) == 18
    )
