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


def test_heal_restores_exactly_seventy_as_in_the_book() -> None:
    assert all(roll_formula(COMBAT_ACTIONS["heal"]["effect"]).total == 70 for _ in range(5))


def test_meteor_swarm_is_forty_d_six_as_in_the_book() -> None:
    assert COMBAT_ACTIONS["meteor_swarm"]["damage"] == "40d6"
    assert all(40 <= roll_formula("40d6").total <= 240 for _ in range(5))


def test_a_flat_amount_reads_plainly() -> None:
    from dndllm26.game.combat import _action_description

    assert "70 healing" in _action_description(COMBAT_ACTIONS["heal"])


def _offered(engine, klass: str, level: int) -> set[str]:
    with Session(engine) as session:
        encounter, _hero = _fight(session, klass, level=level)
        return {a["id"] for a in encounter_detail(session, encounter.campaign_id)["legal_actions"]}


def test_meteor_swarm_waits_for_level_seventeen(engine) -> None:
    assert "meteor_swarm" not in _offered(engine, "Wizard", 16)
    assert {"meteor_swarm", "chain_lightning"} <= _offered(engine, "Wizard", 17)


def test_fire_storm_and_heal_for_a_level_thirteen_cleric(engine) -> None:
    assert {"fire_storm", "heal"} <= _offered(engine, "Cleric", 13)


def test_warlocks_get_mystic_arcanum_once_a_long_rest() -> None:
    from dndllm26.game.catalog import uses_at

    for key, level in (("circle_of_death", 11), ("finger_of_death", 13)):
        spell = COMBAT_ACTIONS[key]
        assert key in CLASSES["Warlock"]["actions"]
        assert spell["min_level"] == level and "spell_level" not in spell
        assert uses_at(key, 20) == 1
        roll_formula(str(spell["damage"]))


def test_a_level_thirteen_warlock_is_offered_both(engine) -> None:
    assert {"circle_of_death", "finger_of_death"} <= _offered(engine, "Warlock", 13)


def test_finger_of_death_is_gone_once_cast(engine) -> None:
    from sqlmodel import select

    from dndllm26.db.models import Combatant
    from tests.game.test_bonus_actions import _act

    with Session(engine) as session:
        encounter, _hero = _fight(session, "Warlock", level=13)
        foe = next(
            c
            for c in session.exec(
                select(Combatant).where(Combatant.encounter_id == encounter.id)
            ).all()
            if c.side == "enemy"
        )
        foe.max_hp = foe.current_hp = 200
        session.add(foe)
        session.commit()
        _act(session, encounter, "finger_of_death", "fod-1", target_id=foe.id, total=15)
        session.refresh(foe)
        assert foe.current_hp < 200  # (the test dice fix the total)
        ids = {a["id"] for a in encounter_detail(session, encounter.campaign_id)["legal_actions"]}
        assert "finger_of_death" not in ids
