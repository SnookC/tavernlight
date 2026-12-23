"""Revivify: a cleric of level 5 can bring back someone who just fell, for a 3rd-level slot and 300 gp."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session, select

from dndllm26.core.errors import ConflictError
from dndllm26.db.models import Character, FallenHero, Turn
from dndllm26.game.history import record_fallen
from dndllm26.game.revivify import revivify, revivify_options
from tests.game.party import make_party, protagonist


def _setup(session, *, gold: int = 300, level: int = 5):
    campaign_id = make_party(session, companions=1)  # Ash the fighter and a dwarf cleric
    hero = protagonist(session, campaign_id)
    cleric = session.exec(
        select(Character).where(
            Character.campaign_id == campaign_id, Character.role != "protagonist"
        )
    ).one()
    cleric.level = level
    cleric.inventory_json = json.dumps([f"{gold} gp"] if gold else [])
    session.add(cleric)
    session.commit()
    record_fallen(session, hero, "Died of wounds fighting Orc.")
    session.commit()
    return campaign_id, cleric


def test_a_fresh_death_can_be_undone(engine) -> None:
    with Session(engine) as session:
        campaign_id, cleric = _setup(session)
        options = revivify_options(session, campaign_id)
        assert [(o["name"], o["caster_id"]) for o in options] == [("Ash", cleric.id)]
        fallen_id = options[0]["fallen_id"]
        message = revivify(session, campaign_id, fallen_id, cleric.id)
        assert "Ash" in message and "Revivify" in message
        back = session.exec(
            select(Character).where(Character.campaign_id == campaign_id, Character.name == "Ash")
        ).one()
        assert back.current_hp == 1 and back.role == "protagonist"
        assert session.get(FallenHero, fallen_id) is None
        session.refresh(cleric)
        assert "300 gp" not in cleric.inventory_json
        assert json.loads(cleric.resources_json)["spell_slots"]["3"] == 1


def test_no_revivify_without_the_price_the_level_or_in_time(engine) -> None:
    with Session(engine) as session:
        campaign_id, _ = _setup(session, gold=100)
        assert revivify_options(session, campaign_id) == []
    with Session(engine) as session:
        campaign_id, _ = _setup(session, level=4)
        assert revivify_options(session, campaign_id) == []
    with Session(engine) as session:
        campaign_id, cleric = _setup(session)
        session.add(
            Turn(campaign_id=campaign_id, speaker="Player", content="We bury Ash and move on.")
        )
        session.commit()
        assert revivify_options(session, campaign_id) == []
        fallen = session.exec(select(FallenHero).where(FallenHero.campaign_id == campaign_id)).one()
        with pytest.raises(ConflictError):
            revivify(session, campaign_id, fallen.id, cleric.id)


def test_a_diamond_will_do_instead_of_coin(engine) -> None:
    with Session(engine) as session:
        campaign_id, cleric = _setup(session, gold=0)
        cleric.inventory_json = json.dumps(["diamond"])
        session.add(cleric)
        session.commit()
        options = revivify_options(session, campaign_id)
        assert options and "diamond" in options[0]["cost"]
        revivify(session, campaign_id, options[0]["fallen_id"], cleric.id)
        session.refresh(cleric)
        assert "diamond" not in cleric.inventory_json


def test_not_in_the_middle_of_a_fight_and_the_routes_work(engine, settings) -> None:
    from fastapi.testclient import TestClient

    from dndllm26.game.combat import start_encounter
    from dndllm26.main import create_app

    with Session(engine) as session:
        campaign_id = make_party(session, companions=1)
        cleric = protagonist(session, campaign_id)  # this time the hero is the cleric
        cleric.character_class, cleric.level = "Cleric", 5
        cleric.inventory_json = json.dumps(["300 gp"])
        session.add(cleric)
        ally = session.exec(
            select(Character).where(
                Character.campaign_id == campaign_id, Character.role != "protagonist"
            )
        ).one()
        session.commit()
        record_fallen(session, ally, "Fell to a bandit.")
        session.commit()
        fallen = session.exec(select(FallenHero).where(FallenHero.campaign_id == campaign_id)).one()
        assert revivify_options(session, campaign_id)
        start_encounter(session, campaign_id, ["bandit"])
        session.commit()
        assert revivify_options(session, campaign_id) == []
        with pytest.raises(ConflictError, match="fight"):
            revivify(session, campaign_id, fallen.id, cleric.id)
    with TestClient(create_app(settings)) as client:
        campaigns = client.get("/api/campaigns").json()
        if campaigns:
            assert client.get(f"/api/campaigns/{campaigns[0]['id']}/revivify").status_code == 200
