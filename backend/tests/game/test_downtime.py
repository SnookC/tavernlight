"""Downtime: days spent in a safe place working, brewing, carousing, researching or recovering."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session, select

from dndllm26.core.errors import ConflictError, ValidationError
from dndllm26.db.models import Character, Turn, WorldState
from dndllm26.game.clock import current_time
from dndllm26.game.downtime import spend_downtime
from tests.game.test_gm_quests import _ready


class Die:
    def __init__(self, value: int) -> None:
        self.value = value

    def randint(self, _low: int, _high: int) -> int:
        return self.value


def _in(session: Session, cid: int, place: str = "The Stonehill Inn") -> Character:
    state = session.exec(select(WorldState).where(WorldState.campaign_id == cid)).one()
    state.current_location = place
    session.add(state)
    hero = session.exec(
        select(Character).where(Character.campaign_id == cid, Character.role == "protagonist")
    ).one()
    hero.inventory_json = json.dumps(["100 gp"])
    session.add(hero)
    session.commit()
    return hero


def _purse(session: Session, hero: Character) -> list[str]:
    session.refresh(hero)
    return json.loads(hero.inventory_json)


def test_working_a_trade_earns_coin_and_passes_the_days(engine) -> None:
    with Session(engine) as session:
        cid = _ready(session)
        hero = _in(session, cid)
        day, _ = current_time(session, cid)
        result = spend_downtime(session, cid, "work", 3, dice=Die(12))
        assert result["days"] == 3
        assert _purse(session, hero) == ["106 gp"]  # a solid result: 2 gp a day
        assert current_time(session, cid) == (day + 3, "morning")
        notes = session.exec(select(Turn.content).where(Turn.campaign_id == cid)).all()
    assert any("3 days" in note and "6 gp" in note for note in notes)


def test_a_poor_showing_still_pays_a_little(engine) -> None:
    with Session(engine) as session:
        cid = _ready(session)
        hero = _in(session, cid)
        spend_downtime(session, cid, "work", 2, dice=Die(1))
        assert _purse(session, hero) == ["100 gp", "2 sp"]


def test_brewing_turns_coin_into_healing_potions(engine) -> None:
    with Session(engine) as session:
        cid = _ready(session)
        hero = _in(session, cid)
        spend_downtime(session, cid, "brew", 2, dice=Die(15))
        assert sorted(_purse(session, hero)) == ["50 gp", "healing potion (2)"]


def test_a_botched_brew_wastes_half_the_herbs(engine) -> None:
    with Session(engine) as session:
        cid = _ready(session)
        hero = _in(session, cid)
        spend_downtime(session, cid, "brew", 2, dice=Die(1))
        assert sorted(_purse(session, hero)) == ["50 gp", "healing potion"]


def test_you_cannot_brew_what_you_cannot_pay_for(engine) -> None:
    with Session(engine) as session:
        cid = _ready(session)
        hero = _in(session, cid)
        hero.inventory_json = json.dumps(["30 gp"])
        session.add(hero)
        session.commit()
        with pytest.raises(ValidationError):
            spend_downtime(session, cid, "brew", 2, dice=Die(15))


def test_a_good_night_out_brings_inspiration(engine) -> None:
    with Session(engine) as session:
        cid = _ready(session)
        hero = _in(session, cid)
        spend_downtime(session, cid, "carouse", 1, dice=Die(18))
        session.refresh(hero)
        assert json.loads(hero.resources_json).get("inspiration") is True
        assert _purse(session, hero) == ["95 gp"]


def test_research_leaves_the_gm_a_lead_to_share(engine) -> None:
    with Session(engine) as session:
        cid = _ready(session)
        _in(session, cid)
        result = spend_downtime(
            session, cid, "research", 2, topic="the Shattered Gate", dice=Die(16)
        )
        notes = session.exec(select(Turn.content).where(Turn.campaign_id == cid)).all()
    assert result["success"] is True
    assert any("the Shattered Gate" in note and "GM" in note for note in notes)


def test_research_needs_a_topic(engine) -> None:
    with Session(engine) as session:
        cid = _ready(session)
        _in(session, cid)
        with pytest.raises(ValidationError):
            spend_downtime(session, cid, "research", 2, topic="  ", dice=Die(16))


def test_the_days_off_leave_the_party_rested_and_free_of_troubles(engine) -> None:
    with Session(engine) as session:
        cid = _ready(session)
        hero = _in(session, cid)
        hero.conditions_json = json.dumps(["poisoned", "exhausted"])
        hero.current_hp = 1
        session.add(hero)
        session.commit()
        spend_downtime(session, cid, "work", 2, dice=Die(10))
        session.refresh(hero)
        assert json.loads(hero.conditions_json) == []
        assert hero.current_hp == hero.max_hp


def test_downtime_needs_a_safe_place_and_a_sensible_length(engine) -> None:
    with Session(engine) as session:
        cid = _ready(session)
        _in(session, cid, "A dark forest road")
        with pytest.raises(ConflictError):
            spend_downtime(session, cid, "work", 2, dice=Die(10))
        _in(session, cid)
        for days in (0, 8):
            with pytest.raises(ValidationError):
                spend_downtime(session, cid, "work", days, dice=Die(10))
        with pytest.raises(ValidationError):
            spend_downtime(session, cid, "juggle", 2, dice=Die(10))
