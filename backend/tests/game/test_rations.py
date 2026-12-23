"""Out in the wild, a long rest eats a ration each; whoever goes hungry recovers only half."""

from __future__ import annotations

import json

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


def test_no_food_means_waking_with_only_half(engine) -> None:
    with Session(engine) as session:
        cid, hero = _camp(session, "Wolf-haunted forest")
        hero.inventory_json = json.dumps(["rope"])
        hero.max_hp = 20
        session.add(hero)
        session.commit()
        events = rest_party(session, cid, "long", 0, dice=Die(6))
        session.refresh(hero)
    assert hero.current_hp == 10
    assert any("nothing to eat" in event for event in events)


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
