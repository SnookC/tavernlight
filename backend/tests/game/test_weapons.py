"""Hero weapon damage follows the weapon in the pack and the hero's ability, as in the rules."""

from __future__ import annotations

import json

from dndllm26.db.models import Character
from dndllm26.game.weapons import hero_damage, main_weapon


def _hero(klass: str, pack: list[str], level: int = 1, **abilities: int) -> Character:
    scores = {"strength": 10, "dexterity": 10, "constitution": 10, "intelligence": 10,
              "wisdom": 10, "charisma": 10, **abilities}  # fmt: skip
    return Character(
        campaign_id=1, name="H", ancestry="Human", character_class=klass, level=level,
        inventory_json=json.dumps(pack), **scores,
    )  # fmt: skip


def test_the_first_weapon_in_the_pack_is_the_one_used() -> None:
    assert main_weapon(_hero("Fighter", ["shield", "+1 longsword", "dagger"])) == (
        "longsword",
        "1d8",
    )
    assert main_weapon(_hero("Barbarian", ["greataxe", "handaxe (2)"])) == ("greataxe", "1d12")
    assert main_weapon(_hero("Rogue", ["shortbow", "lockpicks"])) == ("shortbow", "1d6")
    assert main_weapon(_hero("Fighter", ["rope"])) == ("", "1d4")


def test_damage_is_weapon_dice_plus_the_attack_ability() -> None:
    assert hero_damage(_hero("Fighter", ["greatsword"], strength=16)) == "2d6+3"
    assert hero_damage(_hero("Rogue", ["rapier"], dexterity=18)) == "1d8+4"
    assert hero_damage(_hero("Fighter", ["longsword"], strength=16), bonus=3) == "1d8+6"


def test_casters_swing_with_the_better_of_strength_and_dexterity() -> None:
    assert hero_damage(_hero("Wizard", ["quarterstaff"], intelligence=18, dexterity=14)) == "1d6+2"


def test_weak_heroes_never_go_below_the_bare_dice() -> None:
    assert hero_damage(_hero("Fighter", ["dagger"], strength=6)) == "1d4"


def test_monks_use_their_martial_arts_die_when_it_is_bigger() -> None:
    assert hero_damage(_hero("Monk", ["shortsword"], dexterity=16)) == "1d6+3"
    assert hero_damage(_hero("Monk", ["dart (10)"], level=5, dexterity=16)) == "1d8+3"
    assert hero_damage(_hero("Monk", [], level=11, dexterity=16)) == "1d10+3"
