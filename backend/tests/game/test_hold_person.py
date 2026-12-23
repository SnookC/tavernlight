"""Hold Person: a humanoid that fails a Wisdom save is paralysed, and tries again each turn."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session, select

from dndllm26.core.errors import ValidationError
from dndllm26.db.models import Combatant
from dndllm26.game.catalog import CLASSES, COMBAT_ACTIONS
from dndllm26.game.combat import CONCENTRATION, held_turn, prepare_combat_action, start_encounter
from tests.game.test_barbarian_paladin import _fight


class Rolls:
    def __init__(self, *values: int) -> None:
        self.values = list(values)

    def randint(self, _low: int, _high: int) -> int:
        return self.values.pop(0)


def test_hold_person_is_a_second_level_concentration_spell_for_the_right_classes() -> None:
    spell = COMBAT_ACTIONS["hold_person"]
    assert spell["spell_level"] == 2 and spell["save"] is True and spell["condition"] == "paralyzed"
    assert "hold_person" in CONCENTRATION
    for klass in ("Cleric", "Bard", "Wizard", "Sorcerer", "Warlock", "Druid"):
        assert "hold_person" in CLASSES[klass]["actions"], klass


def test_a_held_foe_loses_its_turn_until_it_breaks_free() -> None:
    foe = Combatant(
        encounter_id=1, name="Bandit", side="enemy", initiative=1, max_hp=10, current_hp=10,
        armor_class=12, conditions_json='["paralyzed"]',
        resources_json=json.dumps({"enemy_key": "bandit", "held_dc": 13}),
    )  # fmt: skip
    events: list[str] = []
    assert held_turn(foe, events, dice=Rolls(5)) is True  # stays held
    assert "paralyzed" in json.loads(foe.conditions_json)
    assert held_turn(foe, events, dice=Rolls(15)) is True  # loses this turn, then breaks free
    assert "paralyzed" not in json.loads(foe.conditions_json)
    assert any("breaks free" in e for e in events)
    loose = Combatant(encounter_id=1, name="B", side="enemy", initiative=1, max_hp=9, current_hp=9,
                      armor_class=12)  # fmt: skip
    assert held_turn(loose, [], dice=Rolls()) is False


def test_it_only_works_on_people(engine) -> None:
    with Session(engine) as session:
        first, me = _fight(session, "Cleric", level=3)
        first.status = "victory"
        session.add(first)
        session.commit()
        encounter = start_encounter(session, first.campaign_id, ["wolf"])
        session.commit()
        wolf = next(
            c
            for c in session.exec(select(Combatant).where(Combatant.encounter_id == encounter.id))
            if c.side == "enemy"
        )
        from dndllm26.game.combat import encounter_detail

        detail = encounter_detail(session, encounter.campaign_id)
        if detail["current_combatant_id"] != detail["protagonist_combatant_id"]:
            pytest.skip("the wolf acted first")
        with pytest.raises(ValidationError):
            prepare_combat_action(
                session,
                campaign_id=encounter.campaign_id,
                encounter_id=encounter.id,
                idempotency_key="hold-the-wolf",
                action_id="hold_person",
                target_id=wolf.id,
                destination_lane=None,
            )
