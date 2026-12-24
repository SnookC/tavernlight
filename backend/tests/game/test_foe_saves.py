"""Foes save with the ability the effect tests, using their stat-block numbers: a zombie shrugs
off a Constitution save far better than a Dexterity one, a mage resists the mind."""

from __future__ import annotations

import json
from types import SimpleNamespace

from dndllm26.game.bosses import FOE_SAVES, SPELL_SAVE_ABILITY, foe_save_bonus
from dndllm26.game.catalog import ENEMIES


def _foe(key: str):
    return SimpleNamespace(side="enemy", resources_json=json.dumps({"enemy_key": key}))


def test_every_monster_has_six_saves() -> None:
    assert set(FOE_SAVES) == set(ENEMIES)
    assert all(len(row) == 6 for row in FOE_SAVES.values())


def test_the_ability_matters() -> None:
    assert foe_save_bonus(_foe("zombie"), "constitution") == 3
    assert foe_save_bonus(_foe("zombie"), "dexterity") == -2
    assert foe_save_bonus(_foe("mage"), "intelligence") == 6
    assert foe_save_bonus(_foe("adult_dragon"), "constitution") == 13


def test_spells_name_the_save_they_call_for() -> None:
    assert SPELL_SAVE_ABILITY["fireball"] == "dexterity"
    assert SPELL_SAVE_ABILITY["cone_of_cold"] == "constitution"
    assert SPELL_SAVE_ABILITY["hold_person"] == "wisdom"
    assert SPELL_SAVE_ABILITY["vicious_mockery"] == "wisdom"


def test_without_an_ability_the_old_rough_bonus_stands() -> None:
    assert foe_save_bonus(_foe("troll")) == 2
