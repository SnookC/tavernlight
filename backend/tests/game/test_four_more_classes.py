"""Sorcerer, Warlock, Druid and Monk; and casters attack with their casting ability."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session, select

from dndllm26.db.models import Combatant
from dndllm26.game.catalog import (
    CLASSES,
    ability_modifier,
    build_hero_sheet,
    proficiency_bonus,
    spell_slots,
)
from dndllm26.game.combat import encounter_detail
from dndllm26.game.spellcasting import CANTRIPS
from tests.game.test_barbarian_paladin import _fight


@pytest.mark.parametrize(
    ("character_class", "ability"),
    [
        ("Wizard", "intelligence"),
        ("Cleric", "wisdom"),
        ("Sorcerer", "charisma"),
        ("Warlock", "charisma"),
        ("Druid", "wisdom"),
        ("Monk", "dexterity"),
        ("Fighter", "strength"),
        ("Rogue", "dexterity"),
    ],
)
def test_each_class_attacks_with_its_main_ability(engine, character_class, ability) -> None:
    with Session(engine) as session:
        encounter, me = _fight(session, character_class)
        if (
            character_class == "Rogue"
        ):  # a rogue's rapier; bare-handed, anyone punches with Strength
            me.inventory_json = json.dumps(["rapier"])
            session.add(me)
            session.commit()
            encounter_detail(session, encounter.campaign_id)
        party = session.exec(
            select(Combatant).where(
                Combatant.encounter_id == encounter.id, Combatant.side == "party"
            )
        ).one()
        assert party.attack_bonus == ability_modifier(getattr(me, ability)) + proficiency_bonus(
            me.level
        )


def test_the_new_classes_come_with_their_signature_moves(engine) -> None:
    expected = {
        "Sorcerer": "fire_bolt",
        "Warlock": "eldritch_blast",
        "Druid": "produce_flame",
        "Monk": "weapon_attack",
    }
    for character_class, action in expected.items():
        with Session(engine) as session:
            encounter, _me = _fight(session, character_class)
            ids = {
                a["id"] for a in encounter_detail(session, encounter.campaign_id)["legal_actions"]
            }
            assert action in ids, (character_class, ids)


def test_spell_slots_for_the_new_casters() -> None:
    assert spell_slots("Sorcerer", 3) == {"1": 4, "2": 2}
    assert spell_slots("Druid", 1) == {"1": 2}
    assert spell_slots("Warlock", 1) == {"1": 1}
    assert spell_slots("Warlock", 5) == {"3": 2}
    assert spell_slots("Monk", 5) == {}


def test_new_cantrips_scale_and_sheets_build() -> None:
    assert {"eldritch_blast", "produce_flame"} <= CANTRIPS
    for name in ("Sorcerer", "Warlock", "Druid", "Monk"):
        assert name in CLASSES
        assert build_hero_sheet("Human", name)["max_hp"] > 0


def test_a_warlock_adds_charisma_to_eldritch_blast_from_level_two() -> None:
    from dndllm26.game.combat import attack_damage_formula, agonizing_blast

    assert agonizing_blast("eldritch_blast", "Warlock", 2, 16, "1d10") == "1d10+3"
    assert agonizing_blast("eldritch_blast", "Warlock", 1, 16, "1d10") == "1d10"
    assert agonizing_blast("fire_bolt", "Warlock", 5, 16, "1d10") == "1d10"
    assert (
        agonizing_blast(
            "eldritch_blast", "Warlock", 5, 16, attack_damage_formula("eldritch_blast", "1d10", 5)
        )
        == "2d10+3"
    )
