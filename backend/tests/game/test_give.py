"""Hand things around the party between fights: a potion to the healer, coin to a friend."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session, select

from dndllm26.core.errors import ConflictError, ValidationError
from dndllm26.db.models import Character, Turn
from dndllm26.game.inventory_moves import give_item
from tests.game.party import make_party


def _two(session: Session):
    cid = make_party(session, companions=1)
    hero, friend = session.exec(
        select(Character).where(Character.campaign_id == cid).order_by(Character.id)
    ).all()
    hero.inventory_json = json.dumps(["shortbow", "healing potion (3)", "15 gp"])
    friend.inventory_json = json.dumps(["mace"])
    session.add_all([hero, friend])
    session.commit()
    return cid, hero, friend


def test_hand_over_potions_and_coin(engine) -> None:
    with Session(engine) as session:
        cid, hero, friend = _two(session)
        give_item(session, cid, hero.id, friend.id, "healing potion", 2)
        give_item(session, cid, hero.id, friend.id, "gp", 5)
        session.refresh(hero)
        session.refresh(friend)
        notes = session.exec(select(Turn.content).where(Turn.speaker == "System")).all()
    assert json.loads(hero.inventory_json) == ["shortbow", "healing potion", "10 gp"]
    assert json.loads(friend.inventory_json) == ["mace", "healing potion (2)", "5 gp"]
    assert any(f"{hero.name} gives {friend.name} 2 healing potions" in note for note in notes)


def test_you_cannot_give_what_you_dont_have(engine) -> None:
    with Session(engine) as session:
        cid, hero, friend = _two(session)
        with pytest.raises(ValidationError):
            give_item(session, cid, hero.id, friend.id, "healing potion", 4)
        with pytest.raises(ValidationError):
            give_item(session, cid, hero.id, friend.id, "gp", 50)
        with pytest.raises(ValidationError):
            give_item(session, cid, hero.id, friend.id, "longsword", 1)
        with pytest.raises(ConflictError):
            give_item(session, cid, hero.id, hero.id, "shortbow", 1)


def test_give_route(settings) -> None:
    from fastapi.testclient import TestClient

    from dndllm26.main import create_app

    with TestClient(create_app(settings)) as client:
        with Session(client.app.state.resources.engine) as session:
            cid, hero, friend = _two(session)
            hero_id, friend_id = hero.id, friend.id
        ok = client.post(f"/api/campaigns/{cid}/characters/{hero_id}/give",
                         json={"item": "Healing potion", "to": friend_id, "amount": 1})  # fmt: skip
        bad = client.post(f"/api/campaigns/{cid}/characters/{hero_id}/give",
                          json={"item": "dragon", "to": friend_id})  # fmt: skip
    assert ok.status_code == 200 and bad.status_code == 422


def test_leave_things_behind(engine) -> None:
    from dndllm26.game.inventory_moves import drop_item

    with Session(engine) as session:
        cid, hero, _friend = _two(session)
        drop_item(session, cid, hero.id, "healing potion", 1)
        session.refresh(hero)
        note = session.exec(select(Turn.content).where(Turn.speaker == "System")).all()[-1]
        assert json.loads(hero.inventory_json) == ["shortbow", "healing potion (2)", "15 gp"]
        assert note == f"{hero.name} leaves behind 1 healing potion."
        with pytest.raises(ValidationError):
            drop_item(session, cid, hero.id, "shortbow", 2)


def test_drop_route(settings) -> None:
    from fastapi.testclient import TestClient

    from dndllm26.main import create_app

    with TestClient(create_app(settings)) as client:
        with Session(client.app.state.resources.engine) as session:
            cid, hero, _friend = _two(session)
            hero_id = hero.id
        ok = client.post(
            f"/api/campaigns/{cid}/characters/{hero_id}/drop", json={"item": "shortbow"}
        )
        again = client.post(
            f"/api/campaigns/{cid}/characters/{hero_id}/drop", json={"item": "shortbow"}
        )
    assert ok.status_code == 200 and again.status_code == 422
