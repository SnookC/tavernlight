"""Forage: in the wild, the party's best survivor can spend a few hours finding food."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session

from dndllm26.core.errors import ConflictError
from dndllm26.game.clock import current_time
from dndllm26.game.forage import forage, forage_dc
from tests.game.test_rest_interrupt import _camp


class Dice:
    def __init__(self, *values: int) -> None:
        self.values = list(values)

    def randint(self, _low: int, _high: int) -> int:
        return self.values.pop(0)


def test_the_land_sets_the_dc() -> None:
    assert forage_dc("Wolf-haunted forest") == 10
    assert forage_dc("The Salt Desert") == 15
    assert forage_dc("Old dwarven mine") == 15


def test_a_good_forage_fills_the_pack_and_takes_hours(engine) -> None:
    with Session(engine) as session:
        cid, hero = _camp(session, "Wolf-haunted forest")
        hero.inventory_json = json.dumps(["rope"])
        session.add(hero)
        session.commit()
        before = current_time(session, cid)
        note = forage(session, cid, dice=Dice(18, 4))
        session.refresh(hero)
        after = current_time(session, cid)
    assert "rations" in note and "success" in note
    assert any(entry.startswith("ration") for entry in json.loads(hero.inventory_json))
    assert after != before


def test_one_forage_a_day_and_only_in_the_wild(engine) -> None:
    with Session(engine) as session:
        cid, _hero = _camp(session, "Wolf-haunted forest")
        forage(session, cid, dice=Dice(2, 1))  # a poor search still uses the day's chance
        with pytest.raises(ConflictError):
            forage(session, cid, dice=Dice(18, 4))
        town, _ = _camp(session, "Market Square")
        with pytest.raises(ConflictError):
            forage(session, town, dice=Dice(18, 4))


def test_forage_route_and_detail(settings) -> None:
    from fastapi.testclient import TestClient

    from dndllm26.main import create_app

    with TestClient(create_app(settings)) as client:
        with Session(client.app.state.resources.engine) as session:
            cid, _hero = _camp(session, "Wolf-haunted forest")
        first = client.post(f"/api/campaigns/{cid}/forage")
        second = client.post(f"/api/campaigns/{cid}/forage")
        detail = client.get(f"/api/campaigns/{cid}").json()
    assert first.status_code == 200 and "Forage:" in first.json()["note"]
    assert second.status_code == 409
    assert detail["foraged_today"] is True
