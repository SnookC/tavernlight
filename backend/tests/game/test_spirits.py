"""Specters and shadows: undead that ordinary steel barely touches."""

from __future__ import annotations

import json
import typing

from dndllm26.db.models import Combatant
from dndllm26.game.bestiary import TRAITS
from dndllm26.game.damage_types import temper
from dndllm26.game.catalog import ENEMIES, ENEMY_GUIDE
from dndllm26.game.combat import (
    lingering_penalty,
    ENEMY_COSTS,
    FEARLESS,
    UNDEAD,
    _enemy_template,
    chilling_touch,
)
from dndllm26.game.monsters import kind_of
from dndllm26.game.fate import FATE_BY_ENEMY, PLURAL
from dndllm26.game.loot import LOOT
from dndllm26.game.schemas import EnemyKey


def _c(key: str, side: str = "enemy") -> Combatant:
    return Combatant(
        encounter_id=1, name=key.title(), side=side, initiative=1, max_hp=30, current_hp=30,
        armor_class=12, resources_json=json.dumps({"enemy_key": key}) if side == "enemy" else "{}",
    )  # fmt: skip


def test_both_are_complete_undead() -> None:
    allowed = set(typing.get_args(EnemyKey))
    for key in ("specter", "shadow"):
        assert key in ENEMIES and key in ENEMY_GUIDE and key in FATE_BY_ENEMY and key in PLURAL
        assert key in allowed and key in ENEMY_COSTS and key in TRAITS and key in LOOT
        assert key in UNDEAD and kind_of(key) == "undead" and key in FEARLESS


def test_names() -> None:
    assert _enemy_template("Specter") == "specter"
    assert _enemy_template("a wailing spirit") == "specter"
    assert _enemy_template("Spectre") == "specter"
    assert _enemy_template("Shadow") == "shadow"
    assert _enemy_template("Shadows") == "shadow"
    assert _enemy_template("Shadow Cultist") == "cultist"


def test_a_specter_halves_steel_magic_or_not_and_a_shadow_doesnt() -> None:
    assert temper("specter", 10, ("slashing",)) == (5, "resists")
    assert temper("shadow", 10, ("slashing",)) == (10, "")
    assert temper("shadow", 10, ("radiant",)) == (20, "vulnerable")


def test_a_shadows_touch_chills_for_the_rest_of_the_fight() -> None:
    hero = _c("Hero", side="party")
    events: list[str] = []
    chilling_touch(_c("shadow"), hero, events)
    assert "chilled" in json.loads(hero.conditions_json)
    assert lingering_penalty(hero) == -2
    other = _c("Hero", side="party")
    chilling_touch(_c("orc"), other, [])
    assert "chilled" not in json.loads(other.conditions_json or "[]")
