"""Spells of 6th to 9th level, so the big slots of levels 11 to 20 have something of their own:
Chain Lightning and Meteor Swarm for wizards and sorcerers, Sunbeam for druids, Heal for clerics
and druids, and Fire Storm for both."""

from __future__ import annotations

import pytest
from sqlmodel import Session

from dndllm26.game.catalog import CLASSES, COMBAT_ACTIONS
from dndllm26.game.combat import encounter_detail
from dndllm26.game.dice import roll_formula
from tests.game.test_barbarian_paladin import _fight

SPELLS = {
    "chain_lightning": (6, 11, {"Wizard", "Sorcerer"}),
    "sunbeam": (6, 11, {"Druid"}),
    "heal": (6, 11, {"Cleric", "Druid"}),
    "fire_storm": (7, 13, {"Cleric", "Druid"}),
    "meteor_swarm": (9, 17, {"Wizard", "Sorcerer"}),
}


@pytest.mark.parametrize("key", SPELLS)
def test_each_spell_is_defined_for_its_classes(key: str) -> None:
    spell_level, min_level, classes = SPELLS[key]
    spell = COMBAT_ACTIONS[key]
    assert spell["spell_level"] == spell_level and spell["min_level"] == min_level
    assert {klass for klass in CLASSES if key in CLASSES[klass]["actions"]} == classes
    roll_formula(str(spell.get("damage") or spell.get("effect")))  # dice the roller accepts


def test_heal_restores_about_seventy() -> None:
    low, high = 10 * 1 + 45, 10 * 4 + 45
    assert all(
        low <= roll_formula(COMBAT_ACTIONS["heal"]["effect"]).total <= high for _ in range(20)
    )


def _offered(engine, klass: str, level: int) -> set[str]:
    with Session(engine) as session:
        encounter, _hero = _fight(session, klass, level=level)
        return {a["id"] for a in encounter_detail(session, encounter.campaign_id)["legal_actions"]}


def test_meteor_swarm_waits_for_level_seventeen(engine) -> None:
    assert "meteor_swarm" not in _offered(engine, "Wizard", 16)
    assert {"meteor_swarm", "chain_lightning"} <= _offered(engine, "Wizard", 17)


def test_fire_storm_and_heal_for_a_level_thirteen_cleric(engine) -> None:
    assert {"fire_storm", "heal"} <= _offered(engine, "Cleric", 13)
