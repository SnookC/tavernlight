"""Bonus actions: rage, Cunning Action, Healing Word, potions and the like leave you your action."""

from __future__ import annotations

import json

from sqlmodel import Session

from dndllm26.db.models import Combatant, DiceRoll
from dndllm26.game.combat import (
    BONUS_ACTIONS,
    apply_combat_roll,
    encounter_detail,
    prepare_combat_action,
)
from tests.game.test_barbarian_paladin import _fight


def _act(session, encounter, action_id, key, target_id=None, lane=None, total=15):
    pending, _ = prepare_combat_action(
        session,
        campaign_id=encounter.campaign_id,
        encounter_id=encounter.id,
        idempotency_key=key,
        action_id=action_id,
        target_id=target_id,
        destination_lane=lane,
    )
    roll = DiceRoll(
        campaign_id=encounter.campaign_id, pending_roll_id=pending.id, formula=pending.formula,
        rolls_json="[15]", total=total, dc=pending.dc, outcome="success", reason=pending.reason,
    )  # fmt: skip
    session.add(roll)
    session.flush()
    events = apply_combat_roll(session, pending.id, roll)
    # What the roll route does once a roll is resolved.
    from dndllm26.db.models import ActionRequest, PendingRoll

    done = session.get(PendingRoll, pending.id)
    done.status = "resolved"
    request = session.get(ActionRequest, done.action_request_id)
    request.status = "complete"
    session.add_all([done, request])
    session.commit()
    return events


def test_the_list_holds_the_rules_bonus_actions() -> None:
    assert {
        "rage",
        "cunning_action",
        "healing_word",
        "second_wind",
        "drink_potion",
    } <= BONUS_ACTIONS
    assert "weapon_attack" not in BONUS_ACTIONS and "fireball" not in BONUS_ACTIONS


def test_a_rogue_dashes_back_then_still_shoots_in_the_same_turn(engine) -> None:
    with Session(engine) as session:
        encounter, me = _fight(session, "Rogue", level=2)
        detail = encounter_detail(session, encounter.campaign_id)
        cunning = next(a for a in detail["legal_actions"] if a["id"] == "cunning_action")
        assert cunning.get("bonus") is True and "Bonus action" in cunning["description"]
        round_before = detail["round_number"]
        events = _act(session, encounter, "cunning_action", "dash-back", lane="back")
        assert not any("Bandit hits" in e or "Bandit misses" in e for e in events)
        detail = encounter_detail(session, encounter.campaign_id)
        assert detail["round_number"] == round_before
        ids = {a["id"] for a in detail["legal_actions"]}
        assert "cunning_action" not in ids and "weapon_attack" in ids
        foe = next(c for c in detail["combatants"] if c["side"] == "enemy")
        _act(session, encounter, "weapon_attack", "then-shoot", target_id=foe["id"], total=5)
        detail = encounter_detail(session, encounter.campaign_id)
        if detail and detail["status"] == "active":
            assert detail["round_number"] == round_before + 1
            assert "cunning_action" in {a["id"] for a in detail["legal_actions"]}
            hero = session.get(Combatant, detail["protagonist_combatant_id"])
            assert not json.loads(hero.resources_json).get("bonus_used")


def test_action_surge_gives_two_more_actions_this_turn(engine) -> None:
    with Session(engine) as session:
        encounter, me = _fight(session, "Fighter", level=2)
        detail = encounter_detail(session, encounter.campaign_id)
        round_before = detail["round_number"]
        foe_id = next(c for c in detail["combatants"] if c["side"] == "enemy")["id"]
        surge = _act(session, encounter, "action_surge", "surge-now")
        assert any("Action Surge" in e for e in surge)
        first = _act(session, encounter, "dodge", "first-action")
        assert not any("Bandit hits" in e or "Bandit misses" in e for e in first)
        detail = encounter_detail(session, encounter.campaign_id)
        assert detail["round_number"] == round_before and detail["legal_actions"]
        hero = session.get(Combatant, detail["protagonist_combatant_id"])
        assert "surging" not in json.loads(hero.conditions_json)
        _act(session, encounter, "weapon_attack", "second-action", target_id=foe_id, total=5)
        detail = encounter_detail(session, encounter.campaign_id)
        if detail and detail["status"] == "active":
            assert detail["round_number"] == round_before + 1


def test_rage_is_not_offered_while_already_raging(engine) -> None:
    with Session(engine) as session:
        encounter, me = _fight(session, "Barbarian", level=1)
        _act(session, encounter, "rage", "rage-once")
        detail = encounter_detail(session, encounter.campaign_id)
        assert "rage" not in {a["id"] for a in detail["legal_actions"]}
