"""Bears, boars and lizardfolk: common foes that used to borrow other monsters' numbers."""

from __future__ import annotations

import json
import typing

from dndllm26.db.models import Combatant
from dndllm26.game.bestiary import TRAITS
from dndllm26.game.catalog import ENEMIES, ENEMY_GUIDE
from dndllm26.game.combat import ENEMY_COSTS, _enemy_template, minotaur_charge
from dndllm26.game.fate import FATE_BY_ENEMY, PLURAL
from dndllm26.game.loot import LOOT, roll_loot
from dndllm26.game.schemas import EnemyKey

NEW = ("brown_bear", "boar", "lizardfolk")


class Rolls:
    def __init__(self, *values: int) -> None:
        self.values = list(values)

    def randint(self, _low: int, _high: int) -> int:
        return self.values.pop(0)


def test_each_is_a_full_monster() -> None:
    allowed = set(typing.get_args(EnemyKey))
    for key in NEW:
        assert key in ENEMIES and key in ENEMY_GUIDE and key in FATE_BY_ENEMY and key in PLURAL
        assert key in allowed and key in ENEMY_COSTS and key in TRAITS and key in LOOT


def test_names_match_without_stealing_others() -> None:
    assert _enemy_template("Brown Bear") == "brown_bear"
    assert _enemy_template("a black bear") == "brown_bear"
    assert _enemy_template("Owlbear") == "owlbear"
    assert _enemy_template("Bugbear") == "bugbear"
    assert _enemy_template("Wild Boar") == "boar"
    assert _enemy_template("Lizardfolk Hunter") == "lizardfolk"
    assert _enemy_template("Werebear") == "werewolf"


def test_beasts_carry_no_coin() -> None:
    assert roll_loot(["brown_bear", "boar"], dice=Rolls(*[3] * 10)) == []


def test_a_boar_charges_once() -> None:
    boar = Combatant(
        encounter_id=1, name="Boar", side="enemy", initiative=1, max_hp=11, current_hp=11,
        armor_class=11, resources_json=json.dumps({"enemy_key": "boar"}),
    )  # fmt: skip
    events: list[str] = []
    assert minotaur_charge(boar, events, dice=Rolls(4)) == 4
    assert minotaur_charge(boar, events, dice=Rolls(4)) == 0
    assert any("charges" in e for e in events)
