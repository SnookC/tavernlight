"""Barbarians rage; Paladins smite and lay on hands. Proficiency grows at 9 as in the rules."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session, select

from dndllm26.db.models import Character, Combatant, DiceRoll, Hero
from dndllm26.game.campaigns import create_campaign
from dndllm26.game.catalog import (
    ABILITIES,
    CLASSES,
    build_hero_sheet,
    proficiency_bonus,
    spell_slots,
)
from dndllm26.game.combat import (
    apply_combat_roll,
    encounter_detail,
    prepare_combat_action,
    start_encounter,
)


@pytest.mark.parametrize(("level", "bonus"), [(1, 2), (4, 2), (5, 3), (8, 3), (9, 4), (10, 4)])
def test_proficiency_bonus_follows_the_table(level, bonus) -> None:
    assert proficiency_bonus(level) == bonus


def test_the_new_classes_have_sheets() -> None:
    barbarian = build_hero_sheet("Half-Orc", "Barbarian")
    assert CLASSES["Barbarian"]["hit_die"] == 12 and barbarian["max_hp"] >= 12
    paladin = build_hero_sheet("Human", "Paladin")
    assert paladin["armor_class"] == 18
    assert spell_slots("Paladin", 1) == {"1": 2} and spell_slots("Paladin", 2) == {"1": 2}


def _fight(session: Session, character_class: str, level: int = 1):
    sheet = build_hero_sheet("Human", character_class)
    hero = Hero(
        name="Hero",
        ancestry="Human",
        character_class=character_class,
        backstory="x",
        **{a: sheet[a] for a in ABILITIES},
        max_hp=40,
        armor_class=sheet["armor_class"],
        speed=30,
    )
    session.add(hero)
    session.flush()
    campaign = create_campaign(
        session,
        title="T",
        setting="A road",
        tone="grim",
        protagonist_id=hero.id,
        companion_ids=[],
        lore_document_ids=[],
    )
    me = session.exec(select(Character).where(Character.campaign_id == campaign.id)).one()
    me.level = level
    session.add(me)
    session.flush()
    encounter = start_encounter(session, campaign.id, ["bandit"])
    return encounter, me


def _resolve(session, encounter, action_id, target_id, rolls=(15,), total=20, hit=True):
    pending, _ = prepare_combat_action(
        session,
        campaign_id=encounter.campaign_id,
        encounter_id=encounter.id,
        idempotency_key=f"k-{action_id}",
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
        outcome="success" if hit else "failure",
        reason=pending.reason,
    )
    session.add(roll)
    session.flush()
    return apply_combat_roll(session, pending.id, roll)


def test_a_barbarian_can_rage_and_rage_lasts_the_fight(engine) -> None:
    with Session(engine) as session:
        encounter, _me = _fight(session, "Barbarian")
        ids = {a["id"] for a in encounter_detail(session, encounter.campaign_id)["legal_actions"]}
        assert "rage" in ids
        events = _resolve(session, encounter, "rage", None)
        party = session.exec(
            select(Combatant).where(
                Combatant.encounter_id == encounter.id, Combatant.side == "party"
            )
        ).one()
        assert "raging" in json.loads(party.conditions_json)
        assert any("Rage" in event or "rage" in event for event in events)


def test_a_level_two_paladin_can_smite_with_a_spell_slot(engine) -> None:
    with Session(engine) as session:
        encounter, _me = _fight(session, "Paladin", level=2)
        actions = {
            a["id"]: a for a in encounter_detail(session, encounter.campaign_id)["legal_actions"]
        }
        assert "divine_smite" in actions and "lay_on_hands" in actions
        assert actions["divine_smite"]["resource"].startswith("Level 1 slot")
