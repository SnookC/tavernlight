"""Burglary, purses, the watch, the judge and the Quiet Table."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session, select

from dndllm26.core.errors import ConflictError
from dndllm26.db.models import Encounter, Turn, WorldState
from dndllm26.game import chase, combat, style
from dndllm26.game.campaigns import build_campaign_context
from dndllm26.game.clock import _set, current_time
from dndllm26.game.combat import active_encounter
from dndllm26.game.crime import houses, trade
from dndllm26.game.market import purse_copper
from dndllm26.game.skills import SKILL_ABILITIES
from tests.game.party import make_party, protagonist
from tests.game.test_bonds import Always


@pytest.fixture
def session(engine):
    with Session(engine) as one:
        yield one


@pytest.fixture(autouse=True)
def calm(monkeypatch):
    monkeypatch.setattr(combat, "run_opening_turns", lambda *_: [])
    before = style._current
    style._current = "true"
    yield
    style._current = before


def night(session: Session, *, level: int = 5, gold: int = 100, companions: int = 0, place: str = "The Gilded Otter, a tavern") -> int:  # fmt: skip
    campaign_id = make_party(session, companions=companions)
    hero = protagonist(session, campaign_id)
    hero.level, hero.max_hp, hero.current_hp = level, 40, 40
    hero.inventory_json = json.dumps(["dagger", f"{gold} gp"])
    state = session.exec(select(WorldState).where(WorldState.campaign_id == campaign_id)).first() or WorldState(campaign_id=campaign_id)  # fmt: skip
    state.current_location = place
    session.add_all([hero, state])
    _set(session, campaign_id, 8, "night")
    session.commit()
    return campaign_id


def gold(session: Session, campaign_id: int) -> int:
    hero = protagonist(session, campaign_id)
    session.refresh(hero)
    return purse_copper(hero) // 100


def mark(session: Session, campaign_id: int) -> str:
    return trade.view(session, campaign_id)["marks"][0]["key"]


def job(session: Session, campaign_id: int) -> dict | None:
    return trade.read(session, campaign_id)["job"]


def caught(session: Session, **more) -> int:
    campaign_id = night(session, **more)
    trade.go_in(session, campaign_id, mark(session, campaign_id))
    for _try in range(3):
        if job(session, campaign_id)["stage"] == "in":
            trade.try_it(session, campaign_id, 0, Always(1))
    assert job(session, campaign_id)["stage"] == "seen"
    return campaign_id


# --- The houses ---


def test_every_wall_has_three_ways_over_it() -> None:
    assert len(houses.HOUSES) >= 12 and len(houses.OBSTACLE) >= 24
    for one in houses.OBSTACLE.values():
        assert len(one.ways) == 3, one.key
        assert len({way.skill for way in one.ways}) >= 2, one.key
        for way in one.ways:
            assert way.skill in SKILL_ABILITIES and 10 <= way.dc <= 16
            assert way.good.strip() != way.bad.strip()
    for one in houses.HOUSES:
        assert len(one.prizes) == 3


# --- By day ---


def test_a_town_has_three_marks_a_week_and_the_woods_have_none(session: Session) -> None:
    campaign_id = night(session)
    seen = trade.view(session, campaign_id)
    assert len(seen["marks"]) == 3 and seen["heat"] == 0 and seen["late"]
    assert trade.view(session, night(session, place="The Blackpine Forest")) is None


def test_who_looks_first_has_it_easier(session: Session) -> None:
    campaign_id = night(session)
    key = mark(session, campaign_id)
    note = trade.case(session, campaign_id, key, Always(20))
    assert "You learn of" in note
    known = trade.view(session, campaign_id)["marks"][0]["known"]
    assert known
    with pytest.raises(ConflictError):
        trade.case(session, campaign_id, key)
    trade.go_in(session, campaign_id, key)
    first = houses.OBSTACLE[job(session, campaign_id)["way"][0]]
    dc = int(trade.view(session, campaign_id)["job"]["ways"][0]["how"].rsplit(" ", 1)[1])
    assert dc == first.ways[0].dc + houses.HOUSE[key].hard - 2


def test_nobody_goes_in_by_daylight(session: Session) -> None:
    campaign_id = night(session)
    _set(session, campaign_id, 9, "morning")
    session.commit()
    with pytest.raises(ConflictError):
        trade.go_in(session, campaign_id, mark(session, campaign_id))


def test_a_purse_a_day(session: Session) -> None:
    campaign_id = night(session)
    before = gold(session, campaign_id)
    trade.work_the_crowd(session, campaign_id, Always(20))
    assert gold(session, campaign_id) > before
    with pytest.raises(ConflictError):
        trade.work_the_crowd(session, campaign_id)
    clumsy = night(session)
    trade.work_the_crowd(session, clumsy, Always(1))
    assert job(session, clumsy)["stage"] == "seen"


# --- By night ---


def test_in_and_out_and_nobody_heard_a_thing(session: Session) -> None:
    campaign_id = night(session)
    before = gold(session, campaign_id)
    key = mark(session, campaign_id)
    trade.go_in(session, campaign_id, key)
    assert "somebody else's house" in trade.busy(session, campaign_id)
    for _zone in houses.ZONES:
        assert trade.view(session, campaign_id)["job"]["stage"] == "in"
        trade.try_it(session, campaign_id, 0, Always(20))
    seen = trade.view(session, campaign_id)
    assert seen["job"] is None and seen["good"] == 1 and len(seen["hot"]) == 3 and seen["heat"] == 1
    assert gold(session, campaign_id) > before
    assert "Nobody heard a thing" in " ".join(session.exec(select(Turn.content)).all())
    assert key not in {one["key"] for one in seen["marks"]}
    paid = gold(session, campaign_id)
    trade.fence(session, campaign_id)
    assert gold(session, campaign_id) - paid == seen["hot_worth"] > 100


def test_leaving_early_is_no_disgrace(session: Session) -> None:
    campaign_id = night(session)
    trade.go_in(session, campaign_id, mark(session, campaign_id))
    trade.try_it(session, campaign_id, 0, Always(20))
    trade.leave(session, campaign_id)
    seen = trade.view(session, campaign_id)
    assert seen["job"] is None and seen["heat"] == 0 and seen["good"] == 0


def test_richer_heroes_find_richer_houses(session: Session) -> None:
    low, high = night(session, level=2), night(session, level=17)
    assert (
        trade.view(session, high)["marks"][0]["worth"]
        > 20 * trade.view(session, low)["marks"][0]["worth"]
    )


# --- Seen ---


def test_run_and_the_watch_runs_too(session: Session) -> None:
    campaign_id = caught(session)
    trade.seen(session, campaign_id, "run")
    running = chase.view(session, campaign_id)
    assert running["mode"] == "quarry" and trade.view(session, campaign_id) is None
    state = chase._state(session, campaign_id)
    chase._put(session, campaign_id, {**state, "gap": 195, "speed": 20})
    session.commit()
    chase.go(session, campaign_id, "dash", dice=Always(15))
    assert job(session, campaign_id) is None and trade.view(session, campaign_id)["heat"] >= 1


def test_run_down_it_is_a_fight_and_a_won_fight_is_loud(session: Session) -> None:
    campaign_id = caught(session)
    trade.seen(session, campaign_id, "run")
    chase.go(session, campaign_id, "stand")
    fight = active_encounter(session, campaign_id)
    assert fight is not None and job(session, campaign_id)["fight"] == fight.id
    row = session.get(Encounter, fight.id)
    row.status = "victory"
    session.add(row)
    trade.after_the_fight(session, row)
    session.commit()
    assert job(session, campaign_id) is None and trade.view(session, campaign_id)["heat"] >= 3


def test_a_lost_fight_loses_the_sack(session: Session) -> None:
    campaign_id = caught(session)
    trade.seen(session, campaign_id, "fight")
    row = session.get(Encounter, active_encounter(session, campaign_id).id)
    row.status = "defeat"
    session.add(row)
    trade.after_the_fight(session, row)
    session.commit()
    assert trade.read(session, campaign_id)["hot"] == []


# --- In court ---


def test_the_fine_is_paid_and_forgotten(session: Session) -> None:
    campaign_id = caught(session, gold=5000)
    trade.seen(session, campaign_id, "yield")
    card = trade.view(session, campaign_id)["job"]
    assert card["stage"] == "court" and card["can_pay"]
    before = gold(session, campaign_id)
    trade.court(session, campaign_id, "talk", Always(20))
    half = trade.view(session, campaign_id)["job"]["fine"]
    assert half * 2 in {card["fine"], card["fine"] - 1}
    trade.court(session, campaign_id, "pay")
    assert gold(session, campaign_id) == before - half and job(session, campaign_id) is None


def test_the_days_are_served(session: Session) -> None:
    campaign_id = caught(session, gold=0)
    trade.seen(session, campaign_id, "yield")
    with pytest.raises(ConflictError):
        trade.court(session, campaign_id, "pay")
    days, day = job(session, campaign_id)["days"], current_time(session, campaign_id)[0]
    trade.court(session, campaign_id, "serve")
    assert current_time(session, campaign_id)[0] == day + days and job(session, campaign_id) is None


def test_an_open_door_in_the_morning_or_twice_the_days(session: Session) -> None:
    campaign_id = caught(session)
    trade.seen(session, campaign_id, "yield")
    trade.court(session, campaign_id, "slip", Always(20))
    assert job(session, campaign_id) is None and trade.view(session, campaign_id)["heat"] >= 3
    clumsy = caught(session)
    trade.seen(session, clumsy, "yield")
    days = job(session, clumsy)["days"]
    trade.court(session, clumsy, "slip", Always(1))
    assert job(session, clumsy)["days"] == days * 2
    with pytest.raises(ConflictError):
        trade.court(session, clumsy, "slip")


# --- The Quiet Table ---


def test_three_good_nights_and_a_chalk_mark(session: Session) -> None:
    campaign_id = night(session, gold=5000)
    for turn in range(3):
        _set(session, campaign_id, 8 + 7 * turn, "night")
        trade.go_in(session, campaign_id, mark(session, campaign_id))
        for _zone in houses.ZONES:
            trade.try_it(session, campaign_id, 0, Always(20))
    assert "a table with four legs" in " ".join(session.exec(select(Turn.content)).all())
    before = trade.view(session, campaign_id)
    assert before["asked"]
    trade.sit_down(session, campaign_id)
    after = trade.view(session, campaign_id)
    assert after["table"] and len(after["marks"]) == 4 and after["hot_worth"] > before["hot_worth"]
    assert "Quiet Table" in build_campaign_context(session, campaign_id, turn_limit=4).world.crime
    assert "3 houses robbed" in trade.told_of(session, campaign_id)


def test_a_town_forgets_in_time(session: Session) -> None:
    state = {"heat": {"riverbend": {"heat": 5, "day": 8}}}
    assert trade.heat(state, "riverbend", 8) == 5 and trade.heat(state, "riverbend", 30) == 2
    assert trade.heat(state, "riverbend", 90) == 0 and trade.heat(state, "elsewhere", 8) == 0


def test_a_story_move_waits_until_the_hero_is_out(session: Session) -> None:
    from dndllm26.game.play import _not_while_hunted

    campaign_id = night(session)
    trade.go_in(session, campaign_id, mark(session, campaign_id))
    with pytest.raises(ConflictError):
        _not_while_hunted(session, campaign_id)
