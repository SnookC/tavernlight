"""A healer companion spends a spell slot to patch up a badly hurt friend instead of attacking."""

from __future__ import annotations

import json

from sqlmodel import Session, select

from dndllm26.db.models import Character, Combatant, Encounter
from dndllm26.game.combat import companion_heals
from tests.game.party import make_party


def _setup(session: Session):
    campaign_id = make_party(session, companions=1)  # Ally0 is a Dwarf Cleric
    cleric = session.exec(
        select(Character).where(
            Character.campaign_id == campaign_id, Character.role != "protagonist"
        )
    ).one()
    hero = session.exec(
        select(Character).where(
            Character.campaign_id == campaign_id, Character.role == "protagonist"
        )
    ).one()
    fight = Encounter(campaign_id=campaign_id, name="Test", status="active")
    session.add(fight)
    session.flush()
    me = Combatant(
        encounter_id=fight.id,
        character_id=cleric.id,
        name=cleric.name,
        side="party",
        initiative=1,
        max_hp=cleric.max_hp,
        current_hp=cleric.max_hp,
        armor_class=16,
    )
    hurt = Combatant(
        encounter_id=fight.id,
        character_id=hero.id,
        name=hero.name,
        side="party",
        initiative=1,
        max_hp=20,
        current_hp=4,
        armor_class=14,
    )
    return cleric, me, hurt


def test_a_cleric_heals_a_friend_below_half_health_and_spends_a_slot(engine) -> None:
    with Session(engine) as session:
        cleric, me, hurt = _setup(session)
        events: list[str] = []
        assert companion_heals(session, me, [me, hurt], events) is True
        assert hurt.current_hp > 4 and any(
            "Cure Wounds" in e or "Healing Word" in e for e in events
        )
        session.refresh(cleric)
        slots = json.loads(cleric.resources_json)["spell_slots"]
        assert slots["1"] == 1


def test_no_healing_when_everyone_is_fine_or_slots_are_gone(engine) -> None:
    with Session(engine) as session:
        cleric, me, hurt = _setup(session)
        hurt.current_hp = 15
        assert companion_heals(session, me, [me, hurt], []) is False
        hurt.current_hp = 4
        cleric.resources_json = json.dumps({"spell_slots": {"1": 0}})
        session.add(cleric)
        session.flush()
        assert companion_heals(session, me, [me, hurt], []) is False


def test_a_seasoned_cleric_companion_heals_with_divine_spark_before_a_slot(engine) -> None:
    with Session(engine) as session:
        cleric, me, hurt = _setup(session)
        cleric.level = 2
        cleric.resources_json = json.dumps(
            {"spell_slots": {"1": 3}, "class_uses": {"turn_undead": 2}}
        )
        session.add(cleric)
        session.flush()
        events: list[str] = []
        assert companion_heals(session, me, [me, hurt], events) is True
        assert any("Divine Spark" in e for e in events), events
        session.refresh(cleric)
        stored = json.loads(cleric.resources_json)
        assert stored["class_uses"]["turn_undead"] == 1 and stored["spell_slots"]["1"] == 3


def test_a_high_level_cleric_casts_heal_on_a_deep_wound(engine) -> None:
    """Cure Wounds barely dents a 150 HP fighter's wounds; a level 11 cleric reaches for Heal."""
    with Session(engine) as session:
        cleric, me, hurt = _setup(session)
        cleric.level = 11
        cleric.resources_json = json.dumps(
            {**json.loads(cleric.resources_json), "class_uses": {"turn_undead": 0}}
        )
        session.add(cleric)
        hurt.max_hp, hurt.current_hp = 150, 20
        session.commit()
        events: list[str] = []
        assert companion_heals(session, me, [me, hurt], events) is True
        assert any("casts Heal" in e for e in events), events
        assert hurt.current_hp >= 75


def test_a_small_wound_still_gets_cure_wounds(engine) -> None:
    with Session(engine) as session:
        cleric, me, hurt = _setup(session)
        cleric.level = 11
        cleric.resources_json = json.dumps(
            {**json.loads(cleric.resources_json), "class_uses": {"turn_undead": 0}}
        )
        session.add(cleric)
        session.commit()
        events: list[str] = []
        assert companion_heals(session, me, [me, hurt], events) is True
        assert not any("casts Heal" in e for e in events), events
