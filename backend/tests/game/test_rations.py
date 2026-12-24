"""Out in the wild, a long rest eats a ration each; whoever goes hungry makes a Constitution save
or gains a level of exhaustion."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session

from dndllm26.game.progression import party_rations, rest_party
from tests.game.test_rest_interrupt import Die, _camp


def test_a_ration_is_eaten_and_the_rest_is_full(engine) -> None:
    with Session(engine) as session:
        cid, hero = _camp(session, "Wolf-haunted forest")
        hero.inventory_json = json.dumps(["rations (3)", "rope"])
        session.add(hero)
        session.commit()
        events = rest_party(session, cid, "long", 0, dice=Die(6))
        session.refresh(hero)
    assert hero.current_hp == hero.max_hp
    assert json.loads(hero.inventory_json) == ["rations (2)", "rope"]
    assert any("eats a ration" in event for event in events)


def _hungry(session: Session, *, con: int = 10, level: int = 0):
    from dndllm26.game.exhaustion import add_exhaustion

    cid, hero = _camp(session, "Wolf-haunted forest")
    hero.inventory_json = json.dumps(["rope"])
    hero.max_hp, hero.constitution = 20, con
    for _ in range(level):
        add_exhaustion(session, hero)
    session.add(hero)
    session.commit()
    return cid, hero


@pytest.mark.parametrize(("die", "level"), [(9, 1), (10, 0)])
def test_no_food_calls_for_a_dc_10_constitution_save(engine, die, level) -> None:
    """2024 rules: a day without enough food is a DC 10 Con save or a level of exhaustion.
    The rest itself still restores every hit point."""
    from dndllm26.game.exhaustion import exhaustion_level

    with Session(engine) as session:
        cid, hero = _hungry(session)
        hero.character_class = "Rogue"  # untrained in Constitution saves
        session.add(hero)
        session.commit()
        events = rest_party(session, cid, "long", 0, dice=Die(die))
        session.refresh(hero)
        assert hero.current_hp == 20
        assert exhaustion_level(hero) == level
    assert any("nothing to eat" in event and "DC 10" in event for event in events)


def test_a_hungry_night_takes_no_exhaustion_away(engine) -> None:
    from dndllm26.game.exhaustion import exhaustion_level

    with Session(engine) as session:
        cid, hero = _hungry(session, level=2)
        rest_party(session, cid, "long", 0, dice=Die(15))
        session.refresh(hero)
        assert exhaustion_level(hero) == 2


def test_an_inn_feeds_you(engine) -> None:
    with Session(engine) as session:
        cid, hero = _camp(session, "The Lantern Inn")
        hero.inventory_json = json.dumps(["rope"])
        session.add(hero)
        session.commit()
        rest_party(session, cid, "long", 0, dice=Die(6))
        session.refresh(hero)
        assert hero.current_hp == hero.max_hp
        assert party_rations(session, cid) == 0


def test_rations_are_counted_across_the_party_and_spelled_any_way(engine) -> None:
    with Session(engine) as session:
        cid, hero = _camp(session, "Wolf-haunted forest")
        hero.inventory_json = json.dumps(["trail rations (2)", "1 ration", "rope"])
        session.add(hero)
        session.commit()
        assert party_rations(session, cid) == 3


def test_a_city_street_sells_food(engine) -> None:
    with Session(engine) as session:
        cid, hero = _camp(session, "Quiet Thoroughfare")
        hero.inventory_json = json.dumps(["rope"])
        session.add(hero)
        session.commit()
        rest_party(session, cid, "long", 0, dice=Die(6))
        session.refresh(hero)
    assert hero.current_hp == hero.max_hp


def test_the_detail_says_when_food_matters(settings) -> None:
    from fastapi.testclient import TestClient

    from dndllm26.main import create_app

    with TestClient(create_app(settings)) as client:
        with Session(client.app.state.resources.engine) as session:
            cid, hero = _camp(session, "Wolf-haunted forest")
            hero.inventory_json = json.dumps(["rations (2)"])
            session.add(hero)
            session.commit()
        detail = client.get(f"/api/campaigns/{cid}").json()
    assert detail["in_the_wild"] is True and detail["rations"] == 2
