"""Six more monsters from the 5e SRD, each with its own trick."""

from __future__ import annotations

import json
import typing

from dndllm26.db.models import Combatant
from dndllm26.game.bestiary import TRAITS
from dndllm26.game.catalog import ENEMIES, ENEMY_GUIDE
from dndllm26.game.combat import (
    ENEMY_COSTS,
    FEARLESS,
    _enemy_template,
    dragon_breath,
    gaze,
    mimic_adhesive,
    rider_damage,
)
from dndllm26.game.fate import FATE_BY_ENEMY, PLURAL
from dndllm26.game.loot import GREAT_FOES
from dndllm26.game.schemas import EnemyKey

NEW = ("hell_hound", "manticore", "wyvern", "gelatinous_cube", "basilisk", "giant_scorpion")


class Rolls:
    def __init__(self, *values: int) -> None:
        self.values = list(values)

    def randint(self, _low: int, _high: int) -> int:
        return self.values.pop(0)


def _c(key: str, side: str = "enemy", hp: int = 40) -> Combatant:
    return Combatant(
        encounter_id=1, name=key.replace("_", " ").title(), side=side, initiative=1,
        max_hp=hp, current_hp=hp, armor_class=13, lane="front",
        resources_json=json.dumps({"enemy_key": key}) if side == "enemy" else "{}",
    )  # fmt: skip


def _conds(item: Combatant) -> list[str]:
    return json.loads(item.conditions_json or "[]")


def test_each_new_monster_is_complete() -> None:
    allowed = set(typing.get_args(EnemyKey))
    for key in NEW:
        assert key in ENEMIES and key in ENEMY_GUIDE and key in FATE_BY_ENEMY and key in PLURAL
        assert key in allowed and key in ENEMY_COSTS and key in TRAITS
    assert "wyvern" in GREAT_FOES and "gelatinous_cube" in FEARLESS


def test_names_find_the_right_monster() -> None:
    assert _enemy_template("Hell Hound") == "hell_hound"
    assert _enemy_template("a pack of hellhounds") == "hell_hound"
    assert _enemy_template("Manticore") == "manticore"
    assert _enemy_template("Wyvern") == "wyvern"
    assert _enemy_template("Gelatinous Cube") == "gelatinous_cube"
    assert _enemy_template("Basilisk") == "basilisk"
    assert _enemy_template("Giant Scorpion") == "giant_scorpion"
    assert _enemy_template("Hill Giant") == "hill_giant"


def test_a_hell_hound_breathes_fire() -> None:
    hound, hero = _c("hell_hound"), _c("Hero", side="party")
    events: list[str] = []
    assert dragon_breath(hound, [hero], events, dice=Rolls(2, *[3] * 5)) is True
    assert hero.current_hp == 40 - 15 and any("fire" in e for e in events)


def test_stings_and_bites_carry_venom() -> None:
    for key, dice in (("wyvern", 7), ("giant_scorpion", 2), ("giant_spider", 2)):
        events: list[str] = []
        hero = _c("Hero", side="party")
        assert rider_damage(None, _c(key), hero, events, dice=Rolls(*[4] * dice)) == (4 * dice, 0)
        assert "poison damage as well" in events[0]
    assert rider_damage(None, _c("orc"), _c("Hero", side="party"), [], dice=Rolls(1)) == (0, 0)


def test_a_gelatinous_cube_engulfs_what_it_hits() -> None:
    hero = _c("Hero", side="party")
    events: list[str] = []
    mimic_adhesive(_c("gelatinous_cube"), hero, events)
    assert "restrained" in _conds(hero) and any("engulf" in e for e in events)


def test_a_basilisks_gaze_stiffens_those_who_fail() -> None:
    caught, steady = _c("Hero", side="party"), _c("Friend", side="party")
    events: list[str] = []
    assert gaze(_c("basilisk"), caught, 0, events, dice=Rolls(3)) is True
    assert gaze(_c("basilisk"), steady, 0, events, dice=Rolls(15)) is False
    assert "restrained" in _conds(caught) and "restrained" not in _conds(steady)
    assert gaze(_c("orc"), _c("X", side="party"), 0, [], dice=Rolls(1)) is False
