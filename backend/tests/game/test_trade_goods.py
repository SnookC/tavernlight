"""Trade goods: bought where they're cheap, sold where they're dear, and only so much a week."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session, select

from dndllm26.core.errors import ConflictError
from dndllm26.db.models import Character, WorldState
from dndllm26.game import trade_goods
from dndllm26.game.campaigns import add_event
from dndllm26.game.clock import sleep_until_morning
from dndllm26.game.market import buy, market_view, purse_copper, sell
from dndllm26.game.prices import price_guide
from dndllm26.game.trade_goods import GOODS, good_named, prices, talk_of_the_market, worth_of
from tests.game.test_market import _at_the_inn, _in_town


def _move(session: Session, cid: int, place: str) -> None:
    state = session.exec(select(WorldState).where(WorldState.campaign_id == cid)).one()
    state.current_location = place
    session.add(state)
    session.commit()


def _days(session: Session, cid: int, count: int) -> None:
    for _night in range(count):
        sleep_until_morning(session, cid)
    session.commit()


def _pack(session: Session, hero: Character) -> list[str]:
    session.refresh(hero)
    return json.loads(hero.inventory_json)


def test_goods_go_by_their_names() -> None:
    assert good_named("bolt of silk") == "bolt of silk"
    assert good_named("3 bolts of silk") == "bolt of silk"
    assert good_named("2 boxes of cloves") == "box of cloves"
    assert good_named("silver bars (4)") == "silver bar"
    assert good_named("silk rope") == ""
    assert worth_of(["2 bolts of silk", "longsword"]) == 20000


def test_a_market_trades_in_goods_at_this_weeks_prices(engine) -> None:
    with Session(engine) as session:
        cid, hero = _in_town(session, ["500 gp"])
        lots = prices(session, cid)
        assert set(lots) == set(GOODS)
        for name, lot in lots.items():
            assert 0.75 * GOODS[name] <= lot.buy <= 1.3 * GOODS[name]
            assert lot.sell < lot.buy
        assert prices(session, cid) == lots  # looking twice changes nothing
        view = market_view(session, cid)
        shown = {entry["item"]: entry for entry in view["stock"]}
        assert shown["bag of ginger"]["shelf"] == "Trade goods"
        assert shown["bag of ginger"]["price_cp"] == lots["bag of ginger"].buy
        assert "they have" in view["notes"]["bag of ginger"]


def test_prices_differ_by_place_and_by_week(engine) -> None:
    with Session(engine) as session:
        cid, _hero = _in_town(session, ["500 gp"])
        here = {name: lot.buy for name, lot in prices(session, cid).items()}
        _days(session, cid, 7)
        later = {name: lot.buy for name, lot in prices(session, cid).items()}
        _move(session, cid, "Neverwinter market")
        there = {name: lot.buy for name, lot in prices(session, cid).items()}
        assert here != later and later != there


def test_there_is_only_so_much_in_a_week(engine) -> None:
    with Session(engine) as session:
        cid, hero = _in_town(session, ["500 gp"])
        stock = prices(session, cid)["bag of ginger"].stock
        with pytest.raises(ConflictError, match=f"only {stock} left"):
            buy(session, cid, hero.id, "bag of ginger", stock + 1)
        before = purse_copper(hero)
        line = buy(session, cid, hero.id, "bag of ginger", stock)
        session.refresh(hero)
        assert before - purse_copper(hero) == stock * prices(session, cid)["bag of ginger"].buy
        assert "ginger" in line and any("ginger" in entry for entry in _pack(session, hero))
        with pytest.raises(ConflictError, match="none left"):
            buy(session, cid, hero.id, "bag of ginger")
        _days(session, cid, 7)
        assert prices(session, cid)["bag of ginger"].stock == stock


def test_goods_sell_for_what_they_are_worth_not_for_half(engine) -> None:
    with Session(engine) as session:
        cid, hero = _in_town(session, ["2 bolts of silk"])
        session.refresh(hero)
        hero.level = 5
        session.add(hero)
        session.commit()
        lot = prices(session, cid)["bolt of silk"]
        assert lot.wanted == 2
        entry = next(e for e in market_view(session, cid)["heroes"][0]["sellable"]
                     if "silk" in e["item"])  # fmt: skip
        assert "they'll take 2 more" in entry["note"]
        sell(session, cid, hero.id, entry["item"], 2)
        session.refresh(hero)
        assert purse_copper(hero) == 2 * lot.sell
        assert not any("silk" in kept for kept in _pack(session, hero))
        assert prices(session, cid)["bolt of silk"].wanted == 0


def test_the_shop_next_door_pays_no_more_than_where_you_bought_it(engine) -> None:
    """Prices are a town's, not a shop's: a couple of days on the road make the difference."""
    with Session(engine) as session:
        cid, hero = _in_town(session, ["500 gp"])
        bought = prices(session, cid)["bag of ginger"]
        buy(session, cid, hero.id, "bag of ginger", 2)
        for number in range(12):
            _move(session, cid, f"market stall {number}")
            assert prices(session, cid)["bag of ginger"].sell <= bought.sell
        _days(session, cid, 3)
        found = set()
        for number in range(12):
            _move(session, cid, f"market town {number}")
            found.add(prices(session, cid)["bag of ginger"].sell)
        assert len(found) > 2


def test_an_inn_has_no_use_for_iron(engine) -> None:
    with Session(engine) as session:
        cid, hero = _at_the_inn(session, ["bar of iron", "50 gp"])
        view = market_view(session, cid)
        assert not any(entry["shelf"] == "Trade goods" for entry in view["stock"])
        with pytest.raises(ConflictError):
            sell(session, cid, hero.id, "bar of iron")
        with pytest.raises(ConflictError):
            buy(session, cid, hero.id, "bag of ginger")


def test_sellers_know_what_is_cheap_this_week(engine, monkeypatch) -> None:
    with Session(engine) as session:
        cid, _hero = _in_town(session, ["500 gp"])
        real = prices(session, cid)
        lot = real["bolt of silk"]
        cheap = type(lot)(lot.name, 7500, 6750, "cheap here this week", 1, 1)
        monkeypatch.setattr(trade_goods, "prices", lambda *_args: {"bolt of silk": cheap})
        said = talk_of_the_market(session, cid)
        assert "bolt of silk 75 gp" in said
        assert said in price_guide("I want to buy something to sell elsewhere", said)
        _move(session, cid, "Deep Forest")
        assert talk_of_the_market(session, cid) == ""
        add_event(session, cid, "choices_updated", {"location": "Neverwinter Market"})
        assert talk_of_the_market(session, cid).startswith("Trade goods at Neverwinter Market (")


def test_a_boutique_deals_in_no_bales(engine) -> None:
    with Session(engine) as session:
        cid, hero = _in_town(session, ["50 gp"], place="Lila's Boutique")
        view = market_view(session, cid)
        assert view["open"] and not any(one["shelf"] == "Trade goods" for one in view["stock"])
        with pytest.raises(ConflictError):
            buy(session, cid, hero.id, "barrel of salt")


def test_traders_bring_word_of_other_markets(engine) -> None:
    with Session(engine) as session:
        cid, _hero = _in_town(session, ["500 gp"])
        for place in ("Neverwinter Market", "Deep Forest", "Triboar Trading Post"):
            add_event(session, cid, "choices_updated", {"location": place, "choices": []})
        session.commit()
        road = market_view(session, cid)["road"]
        assert road and all(line.split(":")[0].endswith(("Market", "Post")) for line in road)
        _move(session, cid, "Neverwinter Market")
        said = {line.split(":")[0] for line in market_view(session, cid)["road"]}
        assert "Neverwinter Market" not in said


def test_a_place_keeps_its_prices_whatever_the_story_calls_it(engine) -> None:
    with Session(engine) as session:
        cid, _hero = _in_town(session, ["500 gp"], place="Grand Bazaar")
        for place in ("Grand Bazaar", "Neverwinter Market"):
            add_event(session, cid, "choices_updated", {"location": place, "choices": []})
        session.commit()
        bazaar = {name: lot.buy for name, lot in prices(session, cid).items()}
        _move(session, cid, "The Grand Bazaar square")
        assert {name: lot.buy for name, lot in prices(session, cid).items()} == bazaar
        _move(session, cid, "Neverwinter docks")
        neverwinter = {name: lot.buy for name, lot in prices(session, cid).items()}
        assert neverwinter != bazaar
        _move(session, cid, "Bertrand's stall")
        assert {name: lot.buy for name, lot in prices(session, cid).items()} == neverwinter
        assert any(one["shelf"] == "Trade goods" for one in market_view(session, cid)["stock"])
        _move(session, cid, "market")  # of the last town
        assert {name: lot.buy for name, lot in prices(session, cid).items()} == neverwinter
        assert {line.split(":")[0] for line in market_view(session, cid)["road"]} <= {
            "Grand Bazaar"
        }
