"""The ladder of the rich, and money put to work."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session, select

from dndllm26.core.errors import ConflictError, NotFoundError, ValidationError
from dndllm26.db.models import Character, Quest, Turn, WorldState
from dndllm26.game.campaigns import build_campaign_context, campaign_detail
from dndllm26.game.clock import sleep_until_morning
from dndllm26.game.fortunes import (
    LADDER,
    about_the_rich,
    climb,
    fortune,
    ladder_view,
    talk_of_the_town,
    who_is_rich,
)
from dndllm26.game.jobs import open_jobs
from dndllm26.game.prompts import build_dm_prompt
from dndllm26.game.ventures import (
    BY_KEY,
    CAP,
    TABLES,
    VENTURES,
    _offers,
    at_work,
    cap_for,
    come_home,
    stake,
    ventures_view,
)
from tests.game.test_gm_quests import _ready
from tests.game.test_inspiration import Dice


def _rich(session: Session, *pack: str, level: int = 5) -> tuple[int, Character]:
    cid = _ready(session)
    state = session.exec(select(WorldState).where(WorldState.campaign_id == cid)).first()
    state = state or WorldState(campaign_id=cid)
    state.current_location = "Phandalin market square"
    hero = session.exec(select(Character).where(Character.campaign_id == cid)).one()
    hero.inventory_json, hero.level = json.dumps(list(pack)), level
    session.add(state)
    session.add(hero)
    session.commit()
    return cid, hero


def _said(session: Session) -> list[str]:
    return list(session.exec(select(Turn.content).where(Turn.speaker == "System")).all())


def test_the_ladder_goes_up() -> None:
    worths = [one.worth for one in LADDER]
    assert worths == sorted(set(worths)) and len({one.name for one in LADDER}) == len(LADDER)
    assert "in history" in LADDER[-1].who


def test_a_fortune_is_coin_goods_and_stakes(engine) -> None:
    with Session(engine) as session:
        cid, _hero = _rich(session, "300 gp", "2 bolts of silk", "longsword")
        assert fortune(session, cid) == 500
        key = _offers(session, cid)[0].key
        stake(session, cid, key, 100)
        assert fortune(session, cid) == 500  # at work, not gone
        view = ladder_view(session, cid)
        assert view["below"][0]["name"] == "Dobbin Marsh"
        assert view["above"][0]["name"] == "Mother Tansy"
        assert view["rank"] == len(LADDER) and view["of"] == len(LADDER) + 1


def test_passing_somebody_is_news_once_and_the_gm_hears(engine) -> None:
    with Session(engine) as session:
        cid, hero = _rich(session, "900 gp")
        news = climb(session, cid)
        assert len(news) == 1 and "richer than Mother Tansy" in news[0]
        assert "Captain Ilse Varn" in news[0] and "2,000 gp" in news[0]
        session.commit()
        assert climb(session, cid) == []
        assert "Mother Tansy" in talk_of_the_town(session, cid)
        context = build_campaign_context(session, cid, turn_limit=5)
        _system, user = build_dm_prompt(context, "I look around.", [])
        assert "People talk of the hero's money" in user
        hero.inventory_json = json.dumps(["5 gp"])  # losing it is no news, nor is winning it back
        session.add(hero)
        session.commit()
        assert climb(session, cid) == []


def test_asked_who_is_rich_the_gm_knows(engine) -> None:
    with Session(engine) as session:
        cid, _ = _rich(session, "445 gp")
        told = who_is_rich(session, cid)
        assert "Lord Emeric Thane" in told and "worth 445 gp" in told and "Mother Tansy" in told
        assert "Dobbin Marsh" not in told
        world = build_campaign_context(session, cid, turn_limit=5)
        asked = build_dm_prompt(world, "Who's the richest person in town?", [])[1]
        assert told in asked
        assert told not in build_dm_prompt(world, "I look at the fountain.", [])[1]


def test_the_gm_knows_the_people_on_the_list() -> None:
    told = about_the_rich("I find Dobbin Marsh and ask for his best trick.")
    assert "delighted for anyone who gets on" in told and "worth 250 gp" in told
    assert "salt merchant" in about_the_rich("What does Ashlock pay for salt?")
    assert about_the_rich("I open the nine doors for the captain and the king.") == ""
    assert "nobody has ever seen" in about_the_rich("Who is the Banker of Nine Doors?")


def test_the_richest_in_history(engine) -> None:
    with Session(engine) as session:
        cid, _hero = _rich(session, "3000000 gp")
        assert "Nobody in history has ever been richer" in climb(session, cid)[0]
        view = ladder_view(session, cid)
        assert view["rank"] == 1 and view["above"] == []


def test_every_venture_is_whole() -> None:
    assert len(BY_KEY) == len(VENTURES) and len(CAP) == 20 and list(CAP) == sorted(CAP)
    for one in VENTURES:
        assert one.risk in TABLES and 1 <= one.weeks <= 4 and one.lost and one.twist and one.spot
    for risk, rows in TABLES.items():
        assert rows[-1][0] == 20 and any(one.risk == risk for one in VENTURES)
        shares = [share for top, share in rows for _ in range(1)]
        assert shares == sorted(shares)
        low = 0
        mean = 0.0
        for top, share in rows:
            mean += (top - low) * share / 20
            low = top
        assert 100 < mean < 130  # worth doing, and no fountain of gold


def test_a_stake_leaves_the_purse_and_comes_back_grown(engine) -> None:
    with Session(engine) as session:
        cid, hero = _rich(session, "300 gp")
        offers = _offers(session, cid)
        assert [one.risk for one in offers] == list(TABLES)
        assert _offers(session, cid) == offers
        fair = offers[1]
        line = stake(session, cid, fair.key, 200)
        assert "puts 200 gp into" in line
        session.refresh(hero)
        assert json.loads(hero.inventory_json) == ["100 gp"]
        due = at_work(session, cid)[0]["due"]
        assert due == 1 + 7 * fair.weeks
        assert come_home(session, cid, due - 1, Dice(15)) == []
        news = come_home(session, cid, due, Dice(15))
        assert "have become 280 gp" in news[0]
        session.refresh(hero)
        assert json.loads(hero.inventory_json) == ["380 gp"]
        assert at_work(session, cid) == [] and come_home(session, cid, due + 1, Dice(20)) == []


def test_the_worst_luck_is_a_job(engine) -> None:
    with Session(engine) as session:
        cid, _hero = _rich(session, "500 gp")
        wild = _offers(session, cid)[2]
        stake(session, cid, wild.key, 100)
        news = come_home(session, cid, 99, Dice(1))
        session.commit()
        assert wild.lost in news[0] and "all 100 gp" in news[0]
        job = open_jobs(session, cid)[0]
        assert job["pay"] == 100 and job["twist"] == wild.twist
        quest = session.exec(select(Quest).where(Quest.title == job["title"])).one()
        assert quest.status == "active" and wild.spot in quest.objective


def test_limits_on_what_and_where(engine) -> None:
    with Session(engine) as session:
        cid, hero = _rich(session, "5000 gp", level=1)
        first, second, third = (one.key for one in _offers(session, cid))
        with pytest.raises(ValidationError, match="between 10 and 50"):
            stake(session, cid, first, 51)
        with pytest.raises(NotFoundError):
            stake(session, cid, "nonsense", 20)
        stake(session, cid, first, 50)
        with pytest.raises(NotFoundError):
            stake(session, cid, first, 50)
        stake(session, cid, second, 50)
        with pytest.raises(ConflictError, match="2 ventures"):
            stake(session, cid, third, 50)
        assert cap_for(20) == 100_000 and cap_for(1) == 50
        state = session.exec(select(WorldState).where(WorldState.campaign_id == cid)).one()
        state.current_location = "Deep Forest"
        session.add(state)
        session.commit()
        view = ventures_view(session, cid)
        assert not view["in_town"] and view["offers"] == [] and len(view["running"]) == 2


def test_the_days_bring_it_home_by_themselves(engine) -> None:
    with Session(engine) as session:
        cid, _hero = _rich(session, "100 gp")
        stake(session, cid, _offers(session, cid)[0].key, 50)
        for _night in range(15):
            sleep_until_morning(session, cid)
        session.commit()
        assert at_work(session, cid) == []
        assert any(line.startswith("A letter from") for line in _said(session))
        detail = campaign_detail(session, cid, turn_limit=5)["fortune"]
        assert detail["worth"] == fortune(session, cid) and "ventures" in detail
