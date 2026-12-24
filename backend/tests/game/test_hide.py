"""A rogue's Cunning Action: hide, then strike from the shadows."""

from __future__ import annotations

import json

from sqlmodel import Session, select

from dndllm26.db.models import Combatant, DiceRoll
from dndllm26.game.combat import (
    apply_combat_roll,
    encounter_detail,
    enemy_target,
    prepare_combat_action,
)
from tests.game.test_barbarian_paladin import _fight


def _do(session, encounter, action_id, target_id, total, rolls, outcome, key):
    pending, _ = prepare_combat_action(
        session,
        campaign_id=encounter.campaign_id,
        encounter_id=encounter.id,
        idempotency_key=key,
        action_id=action_id,
        target_id=target_id,
        destination_lane=None,
    )
    roll = DiceRoll(
        campaign_id=encounter.campaign_id,
        pending_roll_id=pending.id,
        formula=pending.formula,
        rolls_json=json.dumps(list(rolls)),
        modifier=0,
        total=total,
        dc=pending.dc,
        outcome=outcome,
        reason=pending.reason,
    )
    session.add(roll)
    session.flush()
    events = apply_combat_roll(session, pending.id, roll)
    pending.status = "resolved"
    session.add(pending)
    session.commit()
    return pending, events


def _me(session, encounter) -> Combatant:
    return session.exec(
        select(Combatant).where(Combatant.encounter_id == encounter.id, Combatant.side == "party")
    ).one()


def test_a_level_two_rogue_can_hide(engine) -> None:
    with Session(engine) as session:
        encounter, _hero = _fight(session, "Rogue", level=2)
        ids = {a["id"] for a in encounter_detail(session, encounter.campaign_id)["legal_actions"]}
        assert "cunning_hide" in ids
        pending, events = _do(session, encounter, "cunning_hide", None, 18, (15,), "success", "h1")
        assert pending.dc == 15  # 2024 Hide: DC 15 Stealth
        assert pending.formula.startswith("1d20+")  # Dexterity and proficiency (Stealth)
        assert any("slips out of sight" in e for e in events)


def test_level_one_rogues_and_fighters_cannot_hide(engine) -> None:
    with Session(engine) as session:
        encounter, _hero = _fight(session, "Rogue", level=1)
        assert "cunning_hide" not in {
            a["id"] for a in encounter_detail(session, encounter.campaign_id)["legal_actions"]
        }


def test_hidden_heroes_strike_better_and_foes_look_elsewhere(engine) -> None:
    with Session(engine) as session:
        encounter, _hero = _fight(session, "Rogue", level=2)
        me = _me(session, encounter)
        me.conditions_json = json.dumps(["hidden"])
        session.add(me)
        session.commit()
        attack = next(
            a
            for a in encounter_detail(session, encounter.campaign_id)["legal_actions"]
            if a["id"] == "weapon_attack"
        )
        assert attack["id"] == "weapon_attack"
        pending, _ = prepare_combat_action(
            session,
            campaign_id=encounter.campaign_id,
            encounter_id=encounter.id,
            idempotency_key="atk",
            action_id="weapon_attack",
            target_id=next(
                c.id
                for c in session.exec(
                    select(Combatant).where(Combatant.encounter_id == encounter.id)
                ).all()
                if c.side == "enemy"
            ),
            destination_lane=None,
        )
        assert json.loads(pending.context_json)["helped_by"] == "Hiding"  # rolled with advantage
        friend = Combatant(
            id=999,
            encounter_id=1,
            name="Friend",
            side="party",
            initiative=1,
            max_hp=10,
            current_hp=10,
            armor_class=12,
            lane="back",
        )
        bandit = Combatant(
            encounter_id=1,
            name="Bandit",
            side="enemy",
            initiative=1,
            max_hp=10,
            current_hp=10,
            armor_class=12,
            resources_json=json.dumps({"enemy_key": "bandit"}),
        )
        me.lane = "front"
        assert enemy_target(bandit, [me, friend]) is friend


def test_anyone_can_hide_from_the_back_lane_as_their_action(engine) -> None:
    from dndllm26.db.models import Character
    from dndllm26.game.skills import skill_bonus

    with Session(engine) as session:
        encounter, hero = _fight(session, "Fighter", level=1)
        ids = {a["id"] for a in encounter_detail(session, encounter.campaign_id)["legal_actions"]}
        assert "hide" not in ids  # too busy in the front line
        me = _me(session, encounter)
        me.lane = "back"
        session.add(me)
        session.commit()
        legal = encounter_detail(session, encounter.campaign_id)["legal_actions"]
        hide = next(a for a in legal if a["id"] == "hide")
        assert not hide.get("bonus")
        pending, events = _do(session, encounter, "hide", None, 18, (15,), "success", "h-any")
        stealth = skill_bonus(session.get(Character, hero.id), "Stealth")
        assert pending.formula == f"1d20{stealth:+d}"
        assert any("slips out of sight" in e for e in events)


def test_elven_boots_help_a_hero_hide_in_a_fight(engine) -> None:
    from dndllm26.db.models import Character

    with Session(engine) as session:
        encounter, hero = _fight(session, "Fighter", level=1)
        character = session.get(Character, hero.id)
        character.inventory_json = json.dumps(["longsword", "boots of elvenkind"])
        session.add(character)
        me = _me(session, encounter)
        me.lane = "back"
        session.add(me)
        session.commit()
        pending, _ = prepare_combat_action(
            session,
            campaign_id=encounter.campaign_id,
            encounter_id=encounter.id,
            idempotency_key="h-boots",
            action_id="hide",
            target_id=None,
            destination_lane=None,
        )
    assert json.loads(pending.context_json)["helped_by"] == "Boots of elvenkind"
