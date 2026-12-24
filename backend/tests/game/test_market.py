"""The market: buy gear at book prices where somebody sells, and sell it back for half."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session, select

from dndllm26.core.errors import ConflictError, ValidationError
from dndllm26.db.models import Character, Turn, WorldState
from dndllm26.game.clock import advance_clock
from dndllm26.game.market import (
    buy,
    market_view,
    price_text,
    purse_copper,
    purse_text,
    sell,
    stocked,
)
from tests.game.party import make_party, protagonist


def _in_town(session: Session, purse: list[str], place: str = "Phandalin market square"):
    campaign_id = make_party(session, companions=0)
    state = session.exec(select(WorldState).where(WorldState.campaign_id == campaign_id)).first()
    if state is None:
        state = WorldState(campaign_id=campaign_id)
    state.current_location = place
    session.add(state)
    hero = protagonist(session, campaign_id)
    assert hero is not None
    hero.inventory_json = json.dumps(["longsword", *purse])
    session.add(hero)
    session.commit()
    return campaign_id, hero


def _at_the_inn(session: Session, purse: list[str]):
    """In a place that isn't safe by its name, where the story has an innkeeper."""
    campaign_id, hero = _in_town(session, purse, place="Lantern Gate")
    session.add(Turn(campaign_id=campaign_id, speaker="DM",
                     content="The innkeeper looks up from the bar."))  # fmt: skip
    session.commit()
    return campaign_id, hero


def test_prices_read_like_coins() -> None:
    assert price_text(1500) == "15 gp"
    assert price_text(150) == "1 gp 5 sp"
    assert price_text(1) == "1 cp"
    assert price_text(150000) == "1,500 gp"


def test_the_market_knows_goods_by_their_usual_names() -> None:
    assert stocked("potion of healing")[0] == "healing potion"
    assert stocked("Leather")[0] == "leather armor"
    assert stocked("rations")[0] == "rations"
    assert stocked("+1 longsword") is None
    assert stocked("ruby") is None


def test_buying_takes_the_price_and_makes_change(engine) -> None:
    with Session(engine) as session:
        cid, hero = _in_town(session, ["14 gp"])
        line = buy(session, cid, hero.id, "rope")
        session.refresh(hero)
        pack = json.loads(hero.inventory_json)
        assert "rope" in pack and "13 gp" in pack
        assert line == f"{hero.name} buys rope for 1 gp. Purse: 13 gp."
        buy(session, cid, hero.id, "flask of oil", quantity=5)
        session.refresh(hero)
        assert purse_text(hero) == "12 gp, 5 sp"
        notes = session.exec(select(Turn.content).where(Turn.campaign_id == cid)).all()
        assert any("buys flask of oil (5)" in note for note in notes)


def test_arrows_come_by_the_score(engine) -> None:
    with Session(engine) as session:
        cid, hero = _in_town(session, ["3 gp"])
        buy(session, cid, hero.id, "arrows", quantity=2)
        session.refresh(hero)
        assert "arrows (40)" in json.loads(hero.inventory_json)


def test_you_cannot_spend_what_you_do_not_have(engine) -> None:
    with Session(engine) as session:
        cid, hero = _in_town(session, ["10 gp"])
        with pytest.raises(ConflictError, match="can't afford"):
            buy(session, cid, hero.id, "chain mail")
        with pytest.raises(ValidationError):
            buy(session, cid, hero.id, "wand of fireballs")


def test_buying_armour_updates_armour_class(engine) -> None:
    with Session(engine) as session:
        cid, hero = _in_town(session, ["80 gp"])
        hero.character_class = "Fighter"
        session.add(hero)
        session.commit()
        buy(session, cid, hero.id, "chain mail")
        session.refresh(hero)
        assert hero.armor_class >= 16


def test_selling_pays_half(engine) -> None:
    with Session(engine) as session:
        cid, hero = _in_town(session, [])
        line = sell(session, cid, hero.id, "longsword")
        session.refresh(hero)
        assert json.loads(hero.inventory_json) == ["7 gp", "5 sp"]
        assert "sells longsword for 7 gp 5 sp" in line
        with pytest.raises(ConflictError):
            sell(session, cid, hero.id, "longsword")


def test_no_market_in_the_wild_or_at_night(engine) -> None:
    with Session(engine) as session:
        cid, hero = _in_town(session, ["10 gp"], place="the Neverwinter Wood")
        with pytest.raises(ConflictError, match="no one selling"):
            buy(session, cid, hero.id, "rope")
        assert market_view(session, cid)["open"] is False
    with Session(engine) as session:
        cid, hero = _in_town(session, ["10 gp"], place="Phandalin")
        with pytest.raises(ConflictError, match="Find a shop"):  # in town, but not at a shop
            buy(session, cid, hero.id, "rope")
    with Session(engine) as session:
        cid, hero = _in_town(session, ["10 gp"])
        advance_clock(session, cid, "night")
        with pytest.raises(ConflictError, match="shut for the night"):
            buy(session, cid, hero.id, "rope")


def test_the_market_view_lists_purses_and_what_each_hero_can_sell(engine) -> None:
    with Session(engine) as session:
        cid, hero = _in_town(session, ["2 gp", "5 sp"])
        view = market_view(session, cid)
    assert view["open"] is True
    me = next(h for h in view["heroes"] if h["id"] == hero.id)
    assert me["purse"] == "2 gp, 5 sp" and me["purse_cp"] == 250
    assert me["sellable"] == [
        {"item": "longsword", "count": 1, "each": "7 gp 5 sp", "in_use": True}
    ]
    assert any(
        item["item"] == "healing potion" and item["price"] == "50 gp" for item in view["stock"]
    )


def test_the_fallen_do_not_shop(engine) -> None:
    with Session(engine) as session:
        cid, hero = _in_town(session, ["10 gp"])
        hero.current_hp = 0
        session.add(hero)
        session.commit()
        with pytest.raises(ConflictError):
            buy(session, cid, hero.id, "rope")
        assert isinstance(session.get(Character, hero.id), Character)


def test_a_room_at_the_inn_makes_tonights_rest_safe(engine) -> None:
    from dndllm26.game.campaigns import campaign_detail
    from dndllm26.game.progression import _safe_to_rest

    with Session(engine) as session:
        cid, hero = _at_the_inn(session, ["1 gp"])
        assert _safe_to_rest(session, cid) is False
        line = buy(session, cid, hero.id, "a room at the inn")
        assert "takes a room at the inn" in line
        session.refresh(hero)
        assert json.loads(hero.inventory_json) == ["longsword", "5 sp"]  # not carried
        assert _safe_to_rest(session, cid) is True
        assert campaign_detail(session, cid, turn_limit=5)["safe_place"] is True
        stock = {s["item"]: s["available"] for s in market_view(session, cid)["stock"]}
        assert stock["a room at the inn"] is False  # already taken tonight
        with pytest.raises(ConflictError, match="already has a room"):
            buy(session, cid, hero.id, "a room at the inn")


def test_the_inn_takes_guests_at_night_when_the_shops_are_shut(engine) -> None:
    with Session(engine) as session:
        cid, hero = _at_the_inn(session, ["1 gp"])
        advance_clock(session, cid, "night")
        view = market_view(session, cid)
        assert view["open"] is True and view["buys"] is False
        stock = {s["item"]: s["available"] for s in view["stock"]}
        assert stock["a room at the inn"] is True and "rope" not in stock
        buy(session, cid, hero.id, "a room at the inn")
        with pytest.raises(ConflictError):
            buy(session, cid, hero.id, "rope")


def test_cheap_goods_still_fetch_a_copper(engine) -> None:
    """A torch costs 1 cp; half of that used to round down to a sale "for 0 cp"."""
    with Session(engine) as session:
        cid, hero = _in_town(session, ["torch (3)"])
        line = sell(session, cid, hero.id, "torch", 2)
        assert "for 2 cp" in line, line
        view = market_view(session, cid)
        mine = next(h for h in view["heroes"] if h["id"] == hero.id)
        assert next(s for s in mine["sellable"] if s["item"] == "torch")["each"] == "1 cp"


def test_the_market_says_what_a_hero_is_not_trained_for(engine) -> None:
    """A monk once bought padded armour that did nothing for them: the view now lists the gear
    each hero isn't trained to use, so the Market can warn before the coin is spent."""
    with Session(engine) as session:
        cid, hero = _in_town(session, ["20 gp"])
        hero.character_class = "Monk"
        session.add(hero)
        session.commit()
        mine = next(h for h in market_view(session, cid)["heroes"] if h["id"] == hero.id)
        assert {"padded armor", "chain mail", "shield", "longsword"} <= set(mine["untrained"])
        assert "dagger" not in mine["untrained"] and "torch" not in mine["untrained"]
        hero.character_class = "Fighter"
        session.add(hero)
        session.commit()
        mine = next(h for h in market_view(session, cid)["heroes"] if h["id"] == hero.id)
        assert mine["untrained"] == []


def test_a_room_costs_five_silver_for_each_traveller(engine) -> None:
    """The book's modest lodging is 5 sp a night per person: a party of two pays 1 gp."""
    with Session(engine) as session:
        cid = make_party(session, companions=1)
        hero = protagonist(session, cid)
        hero.inventory_json = json.dumps(["2 gp"])
        session.add(hero)
        session.add(Turn(campaign_id=cid, speaker="DM", content="The innkeeper greets you."))
        session.commit()
        line = buy(session, cid, hero.id, "a room at the inn")
        assert "(1 gp)" in line, line
        session.refresh(hero)
        assert purse_copper(hero) == 100
