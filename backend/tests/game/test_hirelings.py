"""Company for coin: hired hands, their wages, and what's theirs."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session, select

from dndllm26.core.errors import ConflictError, ValidationError
from dndllm26.db.models import Character, Turn, WorldState
from dndllm26.game.clock import _set, current_time
from dndllm26.game.hirelings import for_hire, hands_view, let_go, take_on, wage_of
from dndllm26.game.inventory_moves import drop_item, give_item
from dndllm26.game.market import purse_copper
from tests.game.party import make_party
from tests.game.test_crafting import _hero
from tests.game.test_harm import _notes


def _town(session: Session, place: str = "The Blue Heron Inn", gold: int = 500, level: int = 5):
    cid, hero = _hero(session, level=level)
    hero.inventory_json = json.dumps(["rapier", f"{gold} gp"])
    state = session.exec(select(WorldState).where(WorldState.campaign_id == cid)).one()
    state.current_location = place
    session.add_all([hero, state])
    session.commit()
    return cid, hero


def _hand(session: Session, cid: int) -> Character | None:
    return next((one for one in session.exec(select(Character).where(
        Character.campaign_id == cid, Character.role == "companion")) if wage_of(one)), None)  # fmt: skip


def test_three_faces_a_week_and_none_in_the_wild(engine) -> None:
    with Session(engine) as session:
        cid, hero = _town(session)
        offers = for_hire(session, cid)
        assert len(offers) == 3 == len({one["character_class"] for one in offers})
        assert hero.character_class not in {one["character_class"] for one in offers}
        assert {one["wage"] for one in offers} == {10} and offers == for_hire(session, cid)
        _set(session, cid, 8, "morning")
        assert [one["name"] for one in for_hire(session, cid)] != [one["name"] for one in offers]
    with Session(engine) as session:
        cid, _hero_ = _town(session, "Deep in the Mirkwood forest")
        assert hands_view(session, cid)["hands"] == []


def test_hired_paid_and_gone_when_the_purse_is_empty(engine) -> None:
    with Session(engine) as session:
        cid, hero = _town(session, gold=25)
        key = for_hire(session, cid)[0]["key"]
        assert "the first one paid" in take_on(session, cid, key)["note"]
        hand = _hand(session, cid)
        assert hand and purse_copper(hero) == 1500
        assert key not in {one["key"] for one in for_hire(session, cid)}
        with pytest.raises(ValidationError):
            take_on(session, cid, key)
        day = current_time(session, cid)[0]
        _set(session, cid, day + 1, "morning")
        session.commit()
        session.refresh(hero)
        assert purse_copper(hero) == 500 and "Wages for" in " ".join(_notes(session, cid))
        _set(session, cid, day + 2, "morning")
        session.commit()
        assert _hand(session, cid) is None and purse_copper(hero) == 500
        assert "looks into your empty purse" in " ".join(_notes(session, cid))


def test_too_poor_and_too_many(engine) -> None:
    with Session(engine) as session:
        cid, hero = _town(session, gold=5)
        with pytest.raises(ConflictError, match="10 gp in hand"):
            take_on(session, cid, for_hire(session, cid)[0]["key"])
        hero.inventory_json = json.dumps(["500 gp"])
        session.add(hero)
        session.commit()
        while len(session.exec(select(Character).where(Character.campaign_id == cid)).all()) < 4:
            take_on(session, cid, for_hire(session, cid)[0]["key"])
        assert hands_view(session, cid)["party_full"]
        with pytest.raises(ConflictError, match="as many as can travel"):
            take_on(session, cid, for_hire(session, cid)[0]["key"])


def test_what_is_theirs_stays_theirs_and_what_is_yours_comes_back(engine) -> None:
    with Session(engine) as session:
        cid, hero = _town(session)
        take_on(session, cid, for_hire(session, cid)[0]["key"])
        hand = _hand(session, cid)
        own = "rations"
        with pytest.raises(ConflictError, match="own, not yours"):
            give_item(session, cid, hand.id, hero.id, own, 1)
        with pytest.raises(ConflictError, match="own, not yours"):
            drop_item(session, cid, hand.id, own, 1)
        give_item(session, cid, hero.id, hand.id, "rapier", 1)
        assert "rapier" not in hero.inventory_json
        let_go(session, cid, hand.id)
        session.refresh(hero)
        assert "rapier" in hero.inventory_json and _hand(session, cid) is None
        with pytest.raises(ValidationError):
            let_go(session, cid, hero.id)


def test_through_the_api(settings) -> None:
    from fastapi.testclient import TestClient

    from dndllm26.main import create_app

    app = create_app(settings)
    paths = [
        (route.path, sorted(route.methods or ()))
        for route in app.routes
        if getattr(route, "methods", None)
    ]
    assert len({(path, *methods) for path, methods in paths}) == len(
        paths
    )  # none is hidden by another
    with TestClient(app) as client:
        assert client.post("/api/campaigns/999/jobs/1/dismiss", json={}).status_code in (
            400,
            404,
            409,
            422,
        )


def test_a_fortnights_wages_are_one_line(engine) -> None:
    from dndllm26.game.hirelings import _wages_told

    with Session(engine) as session:
        cid = make_party(session)
        for _day in range(13):
            _wages_told(session, cid, "Linus", 40, 1)
            session.flush()
        _wages_told(session, cid, "Linus", 80, 2)
        session.flush()
        assert _notes(session, cid)[1:] == ["Wages for Linus, 15 days: 600 gp."]
        session.add(Turn(campaign_id=cid, speaker="Player", content="I go on."))
        session.flush()
        _wages_told(session, cid, "Linus", 40, 1)
        session.flush()
        assert _notes(session, cid)[-1] == "Wages for Linus: 40 gp."
