"""A healing potion in the pack can be drunk mid-fight: 2d4+2 back, one potion fewer."""

from __future__ import annotations

import json

from sqlmodel import Session, select

from dndllm26.db.models import Character, Combatant, DiceRoll
from dndllm26.game.combat import apply_combat_roll, encounter_detail, prepare_combat_action
from tests.game.test_morale import _fight


def _hero(session: Session, campaign_id: int) -> Character:
    return session.exec(select(Character).where(Character.campaign_id == campaign_id)).one()


def _ids(session: Session, encounter) -> set[str]:
    detail = encounter_detail(session, encounter.campaign_id)
    return {str(item["id"]) for item in detail["legal_actions"]}


def test_the_potion_action_appears_only_with_a_potion_in_the_pack(engine) -> None:
    with Session(engine) as session:
        encounter, _foes = _fight(session, ["bandit"])
        hero = _hero(session, encounter.campaign_id)
        hero.inventory_json = json.dumps(["torch", "10 gp"])
        session.add(hero)
        me = session.exec(
            select(Combatant).where(
                Combatant.encounter_id == encounter.id, Combatant.side == "party"
            )
        ).one()
        me.current_hp = 1
        session.add(me)
        session.commit()
        assert "drink_potion" not in _ids(session, encounter)
        hero.inventory_json = json.dumps(["torch", "healing potion (2)"])
        session.add(hero)
        me = session.exec(
            select(Combatant).where(
                Combatant.encounter_id == encounter.id, Combatant.side == "party"
            )
        ).one()
        me.current_hp = max(1, me.current_hp)  # hurt but standing (at 0 the fight would be lost)
        session.add(me)
        session.commit()
        detail = encounter_detail(session, encounter.campaign_id)
        potion = next(item for item in detail["legal_actions"] if item["id"] == "drink_potion")
        assert potion["resource"] == "2 in your pack"


def test_drinking_heals_and_uses_up_one_potion(engine) -> None:
    with Session(engine) as session:
        encounter, _foes = _fight(session, ["bandit"])
        hero = _hero(session, encounter.campaign_id)
        hero.inventory_json = json.dumps(["potion of healing"])
        session.add(hero)
        me = session.exec(
            select(Combatant).where(
                Combatant.encounter_id == encounter.id, Combatant.side == "party"
            )
        ).one()
        me.current_hp = 10
        session.add(me)
        session.commit()
        pending, _ = prepare_combat_action(
            session,
            campaign_id=encounter.campaign_id,
            encounter_id=encounter.id,
            idempotency_key="drink",
            action_id="drink_potion",
            target_id=None,
            destination_lane=None,
        )
        assert pending.formula == "2d4+2"
        session.refresh(hero)
        assert json.loads(hero.inventory_json) == []
        roll = DiceRoll(
            campaign_id=encounter.campaign_id,
            pending_roll_id=pending.id,
            formula=pending.formula,
            rolls_json="[3, 4]",
            modifier=2,
            total=9,
            dc=pending.dc,
            outcome="success",
            reason=pending.reason,
        )
        session.add(roll)
        session.flush()
        events = apply_combat_roll(session, pending.id, roll)
        assert any("recovers 9 HP" in event for event in events)


def test_no_potion_offered_at_full_health(engine) -> None:
    with Session(engine) as session:
        encounter, _foes = _fight(session, ["bandit"])
        hero = _hero(session, encounter.campaign_id)
        hero.inventory_json = json.dumps(["healing potion"])
        session.add(hero)
        me = session.exec(
            select(Combatant).where(
                Combatant.encounter_id == encounter.id, Combatant.side == "party"
            )
        ).one()
        me.current_hp = me.max_hp
        hero.current_hp = hero.max_hp
        session.add_all([me, hero])
        session.commit()
        assert "drink_potion" not in _ids(session, encounter)


def test_second_wind_waits_until_you_are_hurt(engine) -> None:
    with Session(engine) as session:
        encounter, _foes = _fight(session, ["bandit"])
        me = session.exec(
            select(Combatant).where(
                Combatant.encounter_id == encounter.id, Combatant.side == "party"
            )
        ).one()
        hero = _hero(session, encounter.campaign_id)
        me.current_hp, hero.current_hp = me.max_hp, hero.max_hp  # the bandit may have struck first
        session.add_all([me, hero])
        session.commit()
        assert "second_wind" not in _ids(session, encounter)
        me.current_hp -= 1
        session.add(me)
        session.commit()
        assert "second_wind" in _ids(session, encounter)
