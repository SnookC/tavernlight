"""Champion fighters crit on 19-20 from level 3; barbarians can attack recklessly from level 2."""

from __future__ import annotations

import json

from sqlmodel import Session, select

from dndllm26.db.models import Combatant, DiceRoll
from dndllm26.game.combat import (
    apply_combat_roll,
    crit_range,
    encounter_detail,
    prepare_combat_action,
)
from tests.game.test_barbarian_paladin import _fight


def test_champions_crit_on_a_nineteen_from_level_three() -> None:
    assert crit_range("Fighter", 3) == 19
    assert crit_range("Fighter", 2) == 20
    assert crit_range("Rogue", 9) == 20


def _attack(session, encounter, action_id, natural, key):
    foe = next(
        c
        for c in session.exec(select(Combatant).where(Combatant.encounter_id == encounter.id)).all()
        if c.side == "enemy"
    )
    pending, _ = prepare_combat_action(
        session,
        campaign_id=encounter.campaign_id,
        encounter_id=encounter.id,
        idempotency_key=key,
        action_id=action_id,
        target_id=foe.id,
        destination_lane=None,
    )
    roll = DiceRoll(
        campaign_id=encounter.campaign_id,
        pending_roll_id=pending.id,
        formula=pending.formula,
        rolls_json=json.dumps([natural]),
        modifier=0,
        total=natural + 5,
        dc=pending.dc,
        outcome="success",
        reason=pending.reason,
    )
    session.add(roll)
    session.flush()
    return pending, apply_combat_roll(session, pending.id, roll)


def test_a_level_three_fighter_crits_on_nineteen(engine) -> None:
    with Session(engine) as session:
        encounter, _me = _fight(session, "Fighter", level=3)
        _pending, events = _attack(session, encounter, "weapon_attack", 19, "c19")
        assert "Critical hit!" in events


def test_a_barbarian_can_attack_recklessly(engine) -> None:
    with Session(engine) as session:
        encounter, _me = _fight(session, "Barbarian", level=2)
        ids = {a["id"] for a in encounter_detail(session, encounter.campaign_id)["legal_actions"]}
        assert "reckless_attack" in ids
        pending, events = _attack(session, encounter, "reckless_attack", 15, "r1")
        assert json.loads(pending.context_json)["helped_by"] == "Reckless"
        assert any("hits" in e for e in events)
        me = session.exec(
            select(Combatant).where(
                Combatant.encounter_id == encounter.id, Combatant.side == "party"
            )
        ).one()
        # Enemies get +2 against a reckless barbarian until the barbarian's next turn.
        assert "reckless" not in json.loads(me.conditions_json)  # cleared once foes have acted


def test_level_one_barbarians_are_not_reckless_yet(engine) -> None:
    with Session(engine) as session:
        encounter, _me = _fight(session, "Barbarian", level=1)
        ids = {a["id"] for a in encounter_detail(session, encounter.campaign_id)["legal_actions"]}
        assert "reckless_attack" not in ids
