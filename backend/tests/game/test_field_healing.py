"""Patching up between fights: potions, healing spells and Lay on Hands outside combat."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session, select

from dndllm26.core.errors import ConflictError, ValidationError
from dndllm26.db.models import Character, Turn
from dndllm26.game.catalog import normalise_resources
from dndllm26.game.combat import start_encounter
from dndllm26.game.field_healing import field_heal, heal_options
from tests.game.party import make_party, protagonist


class Rolls:
    def __init__(self, *values: int) -> None:
        self.values = list(values)

    def randint(self, _low: int, _high: int) -> int:
        return self.values.pop(0)


def _slots(character: Character) -> dict:
    return normalise_resources(
        character.character_class, character.level, json.loads(character.resources_json)
    )["spell_slots"]


def _cleric(session: Session, campaign_id: int) -> Character:
    return session.exec(
        select(Character)
        .where(Character.campaign_id == campaign_id)
        .where(Character.role != "protagonist")
    ).first()


def test_a_cleric_can_cast_cure_wounds_after_a_fight(engine) -> None:
    with Session(engine) as session:
        campaign_id = make_party(session)
        hero, cleric = protagonist(session, campaign_id), _cleric(session, campaign_id)
        hero.current_hp = 2
        session.add(hero)
        session.commit()
        methods = {(o["healer_id"], o["method"]) for o in heal_options(session, campaign_id)}
        assert (cleric.id, "cure_wounds") in methods
        slots_before = sum(_slots(cleric).values())
        message = field_heal(
            session, campaign_id, cleric.id, "cure_wounds", hero.id, dice=Rolls(2, 3)
        )
        session.refresh(hero)
        session.refresh(cleric)
        assert hero.current_hp == 10  # 2 + (2 + 3 + Wisdom)
        assert sum(_slots(cleric).values()) == slots_before - 1
        assert "Cure Wounds" in message and "8 HP" in message
        last = session.exec(
            select(Turn).where(Turn.campaign_id == campaign_id).order_by(Turn.id.desc())
        ).first()
        assert last.speaker == "System" and "Cure Wounds" in last.content


def test_healing_never_goes_past_full(engine) -> None:
    with Session(engine) as session:
        campaign_id = make_party(session)
        hero, cleric = protagonist(session, campaign_id), _cleric(session, campaign_id)
        hero.current_hp = hero.max_hp - 1
        session.add(hero)
        session.commit()
        field_heal(session, campaign_id, cleric.id, "cure_wounds", hero.id, dice=Rolls(8, 8))
        session.refresh(hero)
        assert hero.current_hp == hero.max_hp


def test_a_healthy_target_or_spent_slots_are_refused(engine) -> None:
    with Session(engine) as session:
        campaign_id = make_party(session)
        hero, cleric = protagonist(session, campaign_id), _cleric(session, campaign_id)
        with pytest.raises(ValidationError, match="full health"):
            field_heal(session, campaign_id, cleric.id, "cure_wounds", hero.id)
        hero.current_hp = 1
        resources = json.loads(cleric.resources_json)
        resources["spell_slots"] = {key: 0 for key in _slots(cleric)}
        cleric.resources_json = json.dumps(resources)
        session.add(hero)
        session.add(cleric)
        session.commit()
        with pytest.raises(ValidationError, match="spell slot"):
            field_heal(session, campaign_id, cleric.id, "cure_wounds", hero.id)
        assert (cleric.id, "cure_wounds") not in {
            (o["healer_id"], o["method"]) for o in heal_options(session, campaign_id)
        }


def test_a_fighter_cannot_cast_cure_wounds(engine) -> None:
    with Session(engine) as session:
        campaign_id = make_party(session)
        hero, cleric = protagonist(session, campaign_id), _cleric(session, campaign_id)
        cleric.current_hp = 1
        session.add(cleric)
        session.commit()
        with pytest.raises(ValidationError):
            field_heal(session, campaign_id, hero.id, "cure_wounds", cleric.id)


def test_drinking_a_potion_uses_it_up(engine) -> None:
    with Session(engine) as session:
        campaign_id = make_party(session, companions=0)
        hero = protagonist(session, campaign_id)
        hero.current_hp = 1
        hero.inventory_json = json.dumps(["healing potion x2", "rope"])
        session.add(hero)
        session.commit()
        assert (hero.id, "potion") in {
            (o["healer_id"], o["method"]) for o in heal_options(session, campaign_id)
        }
        field_heal(session, campaign_id, hero.id, "potion", hero.id, dice=Rolls(1, 1))
        session.refresh(hero)
        assert hero.current_hp == 5  # 1 + (1 + 1 + 2)
        assert "healing potion" in hero.inventory_json and "x2" not in hero.inventory_json


def test_no_patching_up_in_the_middle_of_a_fight(engine) -> None:
    with Session(engine) as session:
        campaign_id = make_party(session)
        hero, cleric = protagonist(session, campaign_id), _cleric(session, campaign_id)
        hero.current_hp = 1
        session.add(hero)
        session.commit()
        start_encounter(session, campaign_id, ["bandit"])
        session.commit()
        assert heal_options(session, campaign_id) == []
        with pytest.raises(ConflictError, match="fight"):
            field_heal(session, campaign_id, cleric.id, "cure_wounds", hero.id)


def test_a_level_eleven_cleric_can_cast_heal_between_fights(engine) -> None:
    with Session(engine) as session:
        campaign_id = make_party(session)
        hero, cleric = protagonist(session, campaign_id), _cleric(session, campaign_id)
        methods = {(o["healer_id"], o["method"]) for o in heal_options(session, campaign_id)}
        assert (cleric.id, "heal") not in methods  # not before level 11
        cleric.level = 11
        hero.max_hp, hero.current_hp = 120, 10
        session.add_all([cleric, hero])
        session.commit()
        methods = {(o["healer_id"], o["method"]) for o in heal_options(session, campaign_id)}
        assert (cleric.id, "heal") in methods
        message = field_heal(session, campaign_id, cleric.id, "heal", hero.id)
        session.refresh(hero)
        assert hero.current_hp >= 65 and "Heal" in message
