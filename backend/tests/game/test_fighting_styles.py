"""Fighting styles: fighters from level 1, paladins and rangers from level 2."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session, select

from dndllm26.core.errors import ConflictError, ValidationError
from dndllm26.db.models import Character, Combatant
from dndllm26.game.combat import start_encounter
from dndllm26.game.fighting_styles import (
    STYLES,
    assign_companion_styles,
    choose_style,
    needs_style,
    style_of,
)
from tests.game.party import make_party, protagonist


def test_who_needs_a_style(engine) -> None:
    with Session(engine) as session:
        campaign_id = make_party(session, companions=0)
        hero = protagonist(session, campaign_id)  # a level 1 fighter
        assert needs_style(hero)
        hero.character_class = "Paladin"
        assert not needs_style(hero)
        hero.level = 2
        assert needs_style(hero)
        hero.character_class = "Wizard"
        assert not needs_style(hero)


def test_choosing_a_style(engine) -> None:
    with Session(engine) as session:
        campaign_id = make_party(session, companions=0)
        hero = protagonist(session, campaign_id)
        with pytest.raises(ValidationError):
            choose_style(session, campaign_id, hero.id, "two_weapon")
        choose_style(session, campaign_id, hero.id, "defense")
        session.refresh(hero)
        assert style_of(hero.resources_json) == "defense"
        with pytest.raises(ConflictError, match="already"):
            choose_style(session, campaign_id, hero.id, "dueling")


def test_styles_change_the_fight_numbers(engine) -> None:
    def fighter(style: str, *pack: str):
        with Session(engine) as session:
            campaign_id = make_party(session, companions=0)
            hero = protagonist(session, campaign_id)
            hero.resources_json = json.dumps({"fighting_style": style} if style else {})
            hero.inventory_json = json.dumps(list(pack))
            session.add(hero)
            session.commit()
            encounter = start_encounter(session, campaign_id, ["bandit"])
            me = session.exec(
                select(Combatant).where(
                    Combatant.encounter_id == encounter.id, Combatant.side == "party"
                )
            ).one()
            return me.armor_class, me.attack_bonus, me.damage_formula

    sword = ("longsword", "shield", "chain mail")
    plain = fighter("", *sword)
    assert fighter("defense", *sword)[0] == plain[0] + 1
    assert fighter("defense", "longsword")[0] == fighter("", "longsword")[0]  # no armour, no help
    assert fighter("dueling", *sword)[2] == "1d8+5" and plain[2] == "1d8+3"
    assert fighter("dueling", "greatsword")[2] == "2d6+3"  # not with two hands
    assert fighter("archery", "longbow")[1] == fighter("", "longbow")[1] + 2
    assert fighter("archery", *sword)[1] == plain[1]
    assert fighter("unarmed_fighting")[2] == "1d8+3"


def test_companions_take_a_style_and_it_survives_a_long_rest(engine) -> None:
    from dndllm26.db.models import WorldState
    from dndllm26.game.progression import rest_party

    with Session(engine) as session:
        campaign_id = make_party(session, companions=1)
        ally = session.exec(
            select(Character).where(
                Character.campaign_id == campaign_id, Character.role != "protagonist"
            )
        ).one()
        ally.character_class, ally.level = "Ranger", 2
        session.add(ally)
        session.commit()
        assign_companion_styles(session, campaign_id)
        session.commit()
        session.refresh(ally)
        assert style_of(ally.resources_json) == "archery"
        state = session.exec(
            select(WorldState).where(WorldState.campaign_id == campaign_id)
        ).first()
        state.current_location = "The Stonehill Inn"
        session.add(state)
        session.commit()
        rest_party(session, campaign_id, "long", 0)
        session.refresh(ally)
        assert style_of(ally.resources_json) == "archery"


def test_gm_sheet_and_routes_know_the_style(engine, settings) -> None:
    from fastapi.testclient import TestClient

    from dndllm26.game.hero_sheet import sheet_markdown
    from dndllm26.game.spellcasting import feature_summary
    from dndllm26.main import create_app

    with Session(engine) as session:
        campaign_id = make_party(session, companions=0)
        hero = protagonist(session, campaign_id)
        hero.resources_json = json.dumps({"fighting_style": "dueling"})
        assert "Dueling style" in feature_summary(hero)
        assert "Fighting style: Dueling" in sheet_markdown(session, hero)
    with TestClient(create_app(settings)) as client:
        assert {s["key"] for s in client.get("/api/fighting-styles").json()} == set(STYLES)
