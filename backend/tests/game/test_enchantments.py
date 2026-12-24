"""Magic weapons when they land."""

from __future__ import annotations

import json

from dndllm26.game.enchantments import dice_only, enchanted_blow
from tests.game.test_treasury import hero


class Die:
    def __init__(self, *values: int) -> None:
        self.values = list(values)

    def randint(self, low: int, high: int) -> int:
        return min(high, max(low, self.values.pop(0) if self.values else 3))


def bound(name: str, **rest):
    return hero(name, resources={"attuned": [name]}, **rest)


def _blow(who, key: str = "ogre", natural: int = 12, critical: bool = False, hp: int = 60, **rest):
    return enchanted_blow(who, key, "the foe", hp, natural=natural, critical=critical,
                          dice=rest.pop("dice", Die()), **rest)  # fmt: skip


def test_a_flame_tongue_burns_twice_over_on_a_critical() -> None:
    sword = bound("flame tongue longsword")
    assert _blow(sword).damage == 6
    assert _blow(sword).lines == ["The flame tongue longsword deals 6 fire more."]
    assert _blow(sword, natural=20, critical=True).damage == 12


def test_fire_does_nothing_to_what_is_made_of_fire() -> None:
    blow = _blow(bound("flame tongue longsword"), key="fire_elemental")
    assert blow.damage == 0
    assert "immune" in blow.lines[0]


def test_a_dragon_slayer_waits_for_dragons() -> None:
    sword = hero("dragon slayer greatsword")
    assert _blow(sword, key="young_dragon").damage == 9
    assert _blow(sword, key="goblin").damage == 0
    assert _blow(sword, key="goblin").lines == []


def test_giant_slayers_and_holy_weapons_know_their_foes() -> None:
    assert _blow(hero("giant slayer battleaxe"), key="hill_giant").damage == 6
    assert _blow(bound("mace of disruption"), key="skeleton").damage == 6
    assert _blow(bound("mace of disruption"), key="bandit").damage == 0


def test_sharpness_and_life_stealing_wait_for_a_natural_20() -> None:
    assert _blow(bound("longsword of sharpness"), natural=19).damage == 0
    assert _blow(bound("longsword of sharpness"), natural=20).damage == 14
    drain = _blow(bound("longsword of life stealing"), natural=20)
    assert (drain.damage, drain.healing) == (15, 15)
    dead = _blow(bound("longsword of life stealing"), key="zombie", natural=20)
    assert (dead.damage, dead.healing) == (0, 0)


def test_a_vorpal_sword_takes_heads_but_not_a_lichs() -> None:
    sword = bound("vorpal longsword")
    assert _blow(sword, natural=20, hp=60).damage == 60
    assert _blow(sword, key="lich", natural=20, hp=200).damage < 60


def test_a_dagger_of_venom_has_one_dose_a_day() -> None:
    dagger = hero("dagger of venom")
    first = _blow(dagger, dice=Die(1, 4, 4))
    assert first.damage == 8
    assert _blow(dagger, dice=Die(1, 4, 4)).damage == 0
    assert json.loads(dagger.resources_json)["venom_used"] is True


def test_only_dice_are_doubled_on_a_critical() -> None:
    assert dice_only("1d8+3") == "1d8"
    assert dice_only("1d8+3d6+4") == "1d8+3d6"
    assert dice_only("2d6") == "2d6"
