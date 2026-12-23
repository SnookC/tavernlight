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


def test_dropping_the_last_foe_with_a_bonus_action_wins_the_fight(engine) -> None:
    from sqlmodel import select

    from dndllm26.db.models import Encounter

    with Session(engine) as session:
        encounter, _me = _fight(session, "Monk", level=2)
        foe = session.exec(
            select(Combatant).where(
                Combatant.encounter_id == encounter.id, Combatant.side == "enemy"
            )
        ).one()
        foe.current_hp = 1  # one blow from the flurry ends it
        session.add(foe)
        session.commit()
        _act(session, encounter, "flurry_of_blows", "flurry-end", target_id=foe.id, total=30)
        session.refresh(foe)
        status = session.get(Encounter, encounter.id).status
    assert foe.defeated
    assert status == "victory"  # not left 'active' with no one to hit


def test_grapple_is_not_offered_when_every_foe_is_already_held(engine) -> None:
    from sqlmodel import select

    with Session(engine) as session:
        encounter, _me = _fight(session, "Fighter", level=1)
        foe = session.exec(
            select(Combatant).where(
                Combatant.encounter_id == encounter.id, Combatant.side == "enemy"
            )
        ).one()
        foe.conditions_json = json.dumps(["grappled"])
        session.add(foe)
        session.commit()
        ids = {a["id"] for a in encounter_detail(session, encounter.campaign_id)["legal_actions"]}
    assert "grapple" not in ids


def test_a_fight_left_open_with_no_foes_standing_is_closed_when_shown(engine) -> None:
    from sqlmodel import select

    from dndllm26.db.models import Encounter

    with Session(engine) as session:
        encounter, _me = _fight(session, "Fighter", level=1)
        foe = session.exec(
            select(Combatant).where(
                Combatant.encounter_id == encounter.id, Combatant.side == "enemy"
            )
        ).one()
        foe.defeated, foe.current_hp = True, 0  # as older versions could leave it
        session.add(foe)
        session.commit()
        encounter_detail(session, encounter.campaign_id)
        assert session.get(Encounter, encounter.id).status == "victory"


def test_a_hero_making_death_saves_is_not_hurried_to_defeat_by_looking(engine) -> None:
    from sqlmodel import select

    from dndllm26.db.models import Encounter

    with Session(engine) as session:
        encounter, _me = _fight(session, "Fighter", level=1)
        me = session.exec(
            select(Combatant).where(
                Combatant.encounter_id == encounter.id, Combatant.side == "party"
            )
        ).one()
        me.current_hp = 0
        session.add(me)
        session.commit()
        encounter_detail(session, encounter.campaign_id)
        assert session.get(Encounter, encounter.id).status == "active"


def test_grapple_names_only_the_foes_not_already_held(engine) -> None:
    from sqlmodel import select

    with Session(engine) as session:
        encounter, _me = _fight(session, "Fighter", level=1)
        foe = session.exec(
            select(Combatant).where(
                Combatant.encounter_id == encounter.id, Combatant.side == "enemy"
            )
        ).one()
        foe.conditions_json = json.dumps(["grappled"])
        loose = Combatant(encounter_id=encounter.id, name="Bandit 2", side="enemy", initiative=1,
                          max_hp=11, current_hp=11, armor_class=12, lane="front",
                          resources_json=json.dumps({"enemy_key": "bandit"}))  # fmt: skip
        session.add_all([foe, loose])
        session.commit()
        actions = {
            a["id"]: a for a in encounter_detail(session, encounter.campaign_id)["legal_actions"]
        }
    assert actions["grapple"]["only_targets"] == [loose.id]


def test_an_automatic_action_leaves_no_dice_line_in_the_story(engine) -> None:
    from sqlmodel import select

    from dndllm26.db.models import Turn
    from dndllm26.game.play import prepare_roll_resolution

    with Session(engine) as session:
        encounter, _me = _fight(session, "Fighter", level=1)
        pending, _ = prepare_combat_action(
            session, campaign_id=encounter.campaign_id, encounter_id=encounter.id,
            idempotency_key="dodge-auto", action_id="dodge", target_id=None, destination_lane=None,
        )  # fmt: skip
        prepare_roll_resolution(
            session, campaign_id=encounter.campaign_id, pending_roll_id=pending.id,
            idempotency_key="dodge-auto-roll",
        )  # fmt: skip
        lines = session.exec(select(Turn.content).where(Turn.speaker == "Roll")).all()
    assert not any(line.startswith("Combat (Dodge)") for line in lines)
