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
    CARGO,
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
    assert len(BY_KEY) == len(VENTURES) + len(CARGO) and len(CAP) == 20 and list(CAP) == sorted(CAP)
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


def test_own_barges_carry_own_salt(engine) -> None:
    from dndllm26.game.holdings import for_the_gm, take_over

    with Session(engine) as session:
        cid, hero = _rich(session, "3000 gp", level=5)
        assert ventures_view(session, cid)["cargo"] == []
        with pytest.raises(NotFoundError, match="not fit to sail"):
            stake(session, cid, "cargo:barges", 100)
        take_over(session, cid, "barges")
        session.flush()
        cargo = ventures_view(session, cid)["cargo"]
        assert [(one["title"], one["most"]) for one in cargo] == [("Salt on Your Barges", 1600)]
        assert "up to 1,600 gp" in for_the_gm(session, cid)
        for one in _offers(session, cid)[:2]:
            stake(session, cid, one.key, 50)
        view = ventures_view(session, cid)
        assert view["full"] and view["cargo"]  # the hero's own boats sail all the same
        with pytest.raises(ValidationError, match="between 10 and 1,600"):
            stake(session, cid, "cargo:barges", 2000)
        assert "loads 1,500 gp of cargo" in stake(session, cid, "cargo:barges", 1500)
        assert ventures_view(session, cid)["cargo"] == []
        session.add(Quest(campaign_id=cid, title="Salt Trade", objective="Sell salt upstream."))
        session.add(Quest(campaign_id=cid, title="Salt in the Wound", objective="Find the doctor."))
        session.flush()
        due = at_work(session, cid)[-1]["due"]
        news = come_home(session, cid, due, Dice(10, 10, 10))
        assert any(
            "Salt on Your Barges: your 1,500 gp have become 1,800 gp" in line for line in news
        )
        over = select(Quest.title).where(Quest.campaign_id == cid, Quest.status == "complete")
        assert session.exec(over).all() == ["Salt Trade"]


@pytest.mark.parametrize("move, gold", [
    ("I buy 1,500 gold worth of salt and send my barges upriver.", 1500),
    ("Tam, load my barges with salt! Here are 800 gold.", 800),
    ("I put 600 gp of salt on the barges.", 600),
    ("I leave Brock until tomorrow and go to the harbor: \"Tam, load my barges again, 900 gold of salt!\"", 900),
    ("What if I put 600 gp of salt on the barges?", 0),
    ("I pay Marlon 100 gold for a coat. Then I send the barges home.", 0),
    ("I walk to Tam Weir. \"1,500 gold of salt on my barges, Tam, and sell it upstream!\"", 1500),
    ("I buy a hat for 5 gp.", 0),
])  # fmt: skip
def test_barges_are_loaded_in_words(engine, move: str, gold: int) -> None:
    from dndllm26.game.holdings import take_over
    from dndllm26.game.play import prepare_action

    with Session(engine) as session:
        cid, _hero_ = _rich(session, "3000 gp", level=5)
        take_over(session, cid, "barges")
        session.commit()
        prepare_action(session, campaign_id=cid, idempotency_key="load", action=move)
        assert sum(one["stake"] for one in at_work(session, cid)) == gold


@pytest.mark.parametrize("move", [
    "I find Captain Roz Tarn and fill the hold of The Good Intention with silk for 5,000 gold, and Tam Weir loads "
    "salt on my barges for 1,600 gold.",
    "I load my barges with salt for 1,600 gold and fill my ship with silk for 5,000 gold.",
    "I put 1,600 gold of salt on my barges, and then I send silk for 5,000 gold on my ship.",
])  # fmt: skip
def test_two_cargoes_in_one_breath(engine, move) -> None:
    from dndllm26.game.deals import close_in_words
    from dndllm26.game.holdings import take_over
    from dndllm26.game.ventures import ventures_view

    with Session(engine) as session:
        cid, _hero = _rich(session, "20000 gp")
        for key in ("barges", "ship"):
            take_over(session, cid, key)
        session.flush()
        told = close_in_words(session, cid, move)
        running = ventures_view(session, cid)["running"]
        assert sorted(one["stake"] for one in running) == [1600, 5000], told
        by_boat = {one["who"]: one["stake"] for one in running}
        assert by_boat == {"Tam Weir": 1600, "Captain Roz Tarn": 5000}


def test_a_captain_at_sea_isnt_in_town(engine) -> None:
    """Roz Tarn loaded the silk, sailed, and waved from the docks the next morning; and she was a he."""
    from dndllm26.game.holdings import for_the_gm, take_over

    with Session(engine) as session:
        cid, _hero = _rich(session, "20000 gp")
        take_over(session, cid, "ship")
        session.flush()
        assert "Captain Roz Tarn (she)" in for_the_gm(session, cid)
        assert "is away" not in for_the_gm(session, cid)
        stake(session, cid, "cargo:ship", 5000)
        told = for_the_gm(session, cid)
        assert (
            "Captain Roz Tarn is away with the hero's cargo, Silk in Your Hold, until about day"
            in told
        )


def test_gems_are_as_good_as_money(engine) -> None:
    with Session(engine) as session:
        cid, hero = _rich(session, "100 gp", level=20)
        before = fortune(session, cid)
        hero.inventory_json = json.dumps(["100 gp", "diamond (2)", "a letter"])
        session.add(hero)
        session.commit()
        assert fortune(session, cid) == before + 10_000
