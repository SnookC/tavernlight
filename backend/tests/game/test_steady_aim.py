"""Steady Aim (rogue, level 3): a bonus action that sets up advantage on the next attack."""

from __future__ import annotations

import json

from sqlmodel import Session, select

from dndllm26.db.models import Combatant
from dndllm26.game.combat import encounter_detail, prepare_combat_action
from tests.game.test_barbarian_paladin import _fight
from tests.game.test_bonus_actions import _act


def test_a_level_three_rogue_steadies_her_aim_then_strikes_with_advantage(engine) -> None:
    with Session(engine) as session:
        encounter, _me = _fight(session, "Rogue", level=3)
        foe = session.exec(
            select(Combatant).where(
                Combatant.encounter_id == encounter.id, Combatant.side == "enemy"
            )
        ).first()
        foe.current_hp = foe.max_hp = 300
        session.add(foe)
        session.commit()
        legal = {
            a["id"]: a for a in encounter_detail(session, encounter.campaign_id)["legal_actions"]
        }
        assert legal["steady_aim"].get("bonus") is True
        _act(session, encounter, "steady_aim", "steady-1")
        legal = {
            a["id"]: a for a in encounter_detail(session, encounter.campaign_id)["legal_actions"]
        }
        assert "steady_aim" not in legal
        assert legal["weapon_attack"]["edge"] == "Advantage: Steady Aim"
        assert "sneak_attack" in legal  # advantage opens a Sneak Attack
        pending, _ = prepare_combat_action(
            session,
            campaign_id=encounter.campaign_id,
            encounter_id=encounter.id,
            idempotency_key="steady-strike",
            action_id="weapon_attack",
            target_id=foe.id,
            destination_lane=None,
        )
        me = session.exec(
            select(Combatant).where(
                Combatant.encounter_id == encounter.id, Combatant.side == "party"
            )
        ).one()
    assert json.loads(pending.context_json)["helped_by"] == "Steady Aim"
    assert "steady" not in json.loads(me.conditions_json)


def test_younger_rogues_and_other_classes_cannot(engine) -> None:
    with Session(engine) as session:
        encounter, _me = _fight(session, "Rogue", level=2)
        ids = {a["id"] for a in encounter_detail(session, encounter.campaign_id)["legal_actions"]}
    assert "steady_aim" not in ids
