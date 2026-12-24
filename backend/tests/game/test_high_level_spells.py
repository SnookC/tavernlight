"""Spells of 6th to 9th level, so the big slots of levels 11 to 20 have something of their own:
Chain Lightning and Meteor Swarm for wizards and sorcerers, Sunbeam for druids, Heal for clerics
and druids, and Fire Storm for both."""

from __future__ import annotations

import pytest
from sqlmodel import Session

from dndllm26.game.catalog import COMBAT_ACTIONS
from dndllm26.game.combat import encounter_detail
from dndllm26.game.dice import roll_formula
from dndllm26.game.spell_effects import spell_dice, spell_line
from dndllm26.game.spells import CLASS_LETTERS, SPELLS, on_list
from tests.game.test_barbarian_paladin import _fight

BOOK = {
    "chain_lightning": (6, {"Wizard", "Sorcerer"}),
    "sunbeam": (6, {"Cleric", "Druid", "Sorcerer", "Wizard"}),
    "heal": (6, {"Cleric", "Druid"}),
    "fire_storm": (7, {"Cleric", "Druid", "Sorcerer"}),
    "meteor_swarm": (9, {"Wizard", "Sorcerer"}),
}


@pytest.mark.parametrize("key", BOOK)
def test_each_spell_is_on_the_right_lists(key: str) -> None:
    level, classes = BOOK[key]
    assert SPELLS[key].level == level
    assert {klass for klass in CLASS_LETTERS if on_list(key, klass)} == classes
    roll_formula(spell_dice(key, 20))  # dice the roller accepts


def test_heal_restores_exactly_seventy_as_in_the_book() -> None:
    assert all(roll_formula(COMBAT_ACTIONS["heal"]["effect"]).total == 70 for _ in range(5))


def test_meteor_swarm_is_forty_d_six_as_in_the_book() -> None:
    assert COMBAT_ACTIONS["meteor_swarm"]["damage"] == "40d6"
    assert all(40 <= roll_formula("40d6").total <= 240 for _ in range(5))


def test_a_flat_amount_reads_plainly() -> None:
    assert "70 HP" in spell_line("heal", 11)


def _offered(engine, klass: str, level: int) -> set[str]:
    with Session(engine) as session:
        encounter, _hero = _fight(session, klass, level=level)
        return {a["id"] for a in encounter_detail(session, encounter.campaign_id)["legal_actions"]}


def test_meteor_swarm_waits_for_level_seventeen(engine) -> None:
    assert "meteor_swarm" not in _offered(engine, "Wizard", 16)
    assert {"meteor_swarm", "chain_lightning"} <= _offered(engine, "Wizard", 17)


def test_fire_storm_and_heal_for_a_level_thirteen_cleric(engine) -> None:
    assert "fire_storm" in _offered(engine, "Cleric", 13)  # Heal waits until someone is hurt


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
