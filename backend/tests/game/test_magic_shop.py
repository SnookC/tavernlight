"""An afternoon at Moonlit Wonders: what a rich beginner ran into when she went shopping for magic."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session, select

from dndllm26.db.models import WorldState
from dndllm26.game.coins import only_shown
from dndllm26.game.deals import money_out_line
from dndllm26.game.holdings import bought_in_story, owned
from dndllm26.game.market import curios, magic_on_the_shelf, magic_shop_line
from dndllm26.game.offers import find_offers, sold_to_the_hero
from dndllm26.game.play import persist_narrative, prepare_action
from dndllm26.game.rules import _a_customer
from dndllm26.game.schemas import RollDecisionOutput
from dndllm26.game.text import in_its_time
from dndllm26.game.traders import _of_place
from dndllm26.game.treasury import identify, value_gp
from dndllm26.game.types import WorldUpdate
from tests.game.test_crafting import _hero, _pack

SHOWN = (
    "Lila’s eyes narrow. “For 8,000 gold pieces, I can offer you the *Amulet of Protection*. It grants "
    "you a +1 bonus to AC and saving throws.” She slides the amulet across the counter."
)
SOLD = (
    "Lila smiles. “You are a shrewd negotiator. For 1,500 gold pieces and the promise of promotion at your "
    "theater, the amulet is yours.” She slides the amulet across the counter, and you slip the coins into "
    "her hand, sealing the deal."
)
OFFER = (
    "“A cloak of protection goes for a lot less than that. I will give you 1,500 gold and tell everybody "
    "at my theater where I got it.”"
)


def _scene(session: Session, cid: int, move: str, told: str, **changes) -> None:
    ready = prepare_action(session, campaign_id=cid, idempotency_key=move, action=move)
    update = WorldUpdate(location="Moonlit Wonders", objective="", summary="", choices=("Go.",),
                         said=move, **changes)  # fmt: skip
    persist_narrative(session, request_id=ready.request_id, world_update=update, dm_text=told)
    session.commit()


def _in_town(session: Session, cid: int, place: str) -> None:
    state = session.exec(select(WorldState).where(WorldState.campaign_id == cid)).one()
    state.current_location = place
    session.add(state)
    session.commit()


# --- What is on the counter -----------------------------------------------------------------------


def test_a_thing_with_a_price_on_it_isnt_yours_yet(engine) -> None:
    with Session(engine) as session:
        cid, hero = _hero(session, level=20)
        hero.inventory_json = json.dumps(["8480 gp"])
        session.commit()
        _in_town(session, cid, "Moonlit Wonders")
        _scene(
            session, cid, "What have you got for me?", SHOWN, items_gained=("amulet of protection",)
        )
        assert _pack(session, hero) == ["8480 gp"]
        _scene(session, cid, OFFER, SOLD, items_lost=("1500 gp",))
        assert sorted(_pack(session, hero)) == ["6980 gp", "amulet of protection"]


def test_what_a_gift_or_a_paid_thing_is(engine) -> None:
    assert only_shown(["amulet of protection"], [], SHOWN, "What have you got?") == [
        "amulet of protection"
    ]
    assert only_shown(["amulet of protection"], ["8000 gp"], SHOWN, "I pay her.") == []
    gift = "“Take it,” says Lila, and hands you the amulet. “You saved my boy.”"
    assert only_shown(["amulet"], [], gift, "I tell her about her son.") == []


@pytest.mark.parametrize(
    ("line", "sells"),
    [
        ("For 8,000 gold pieces, I can offer you the Amulet of Protection.", True),
        ("I can let you have the cloak for 400 gold.", True),
        ("It costs 10,000 gold pieces.", True),
        ("I'll give you 40 gold for the vial.", False),
        ("I can offer you 300 gold for the amulet.", False),
        ("He offers you a fair price: 30 gold.", False),
    ],
)
def test_whose_price_it_is(line: str, sells: bool) -> None:
    assert sold_to_the_hero(line) is sells


def test_a_sellers_price_is_no_offer_for_your_own_things() -> None:
    assert find_offers(SHOWN, "What have you got?", ["amulet of protection"], 20) == []
    paid = "“I'll give you 300 gold for the amulet,” she says."
    assert (
        find_offers(paid, "I show her my amulet.", ["amulet of protection"], 20)[0]["price"]
        == 30000
    )


def test_your_own_theater_isnt_what_you_bought(engine) -> None:
    with Session(engine) as session:
        cid, hero = _hero(session, level=20)
        hero.inventory_json = json.dumps(["90000 gp"])
        session.commit()
        bought_in_story(session, cid, "Deal! I buy the old mill for 2,000 gold.",
                        "“The mill is yours,” he says, and hands you the keys.", ["2000 gp"])  # fmt: skip
        before = [one.title for one, _bad in owned(session, cid)]
        assert len(before) == 1
        assert bought_in_story(session, cid, OFFER, SOLD, ["1500 gp"]) == ""
        assert [one.title for one, _bad in owned(session, cid)] == before


# --- The names of things --------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("name", "like"),
    [
        ("amulet of protection", "ring of protection"),
        ("pendant of warding", "ring of protection"),
        ("cloak of shadows", "cloak of elvenkind"),
        ("boots of stealth", "boots of elvenkind"),
        ("ring of luck", "stone of good luck"),
        ("belt of strength", "gauntlets of ogre power"),
        ("satchel of holding", "bag of holding"),
        ("cloak of protection", "cloak of protection"),
    ],
)
def test_what_storytellers_call_things(name: str, like: str) -> None:
    found = identify(name)
    assert found is not None and found.name == like


def test_ordinary_things_stay_ordinary() -> None:
    for name in ("amulet", "ring of keys", "cloak of wool", "bag of flour", "pendant of the sun"):
        assert identify(name) is None, name


# --- The dealer and the shelf ---------------------------------------------------------------------


def test_a_shop_with_a_dreamy_name_sells_magic() -> None:
    assert "magic" in _of_place("Moonlit Wonders") and "magic" in _of_place(
        "The Cabinet of Curiosities"
    )
    assert "magic" not in _of_place("The Counting House")


def test_the_gm_knows_what_the_dealer_has(engine) -> None:
    with Session(engine) as session:
        cid, _who = _hero(session, level=20)
        _in_town(session, cid, "Temple")
        shelf = magic_on_the_shelf(session, cid)
        goods = curios(session, cid)
        assert len(goods) == 4 and all(name in shelf for name, *_rest in goods)
        assert f"{value_gp(goods[0][0]):,} gp" in shelf
        _in_town(session, cid, "Moonlit Wonders")
        assert curios(session, cid) == goods  # what the temple hears of is what the shop has
        line = magic_shop_line("What have you got?", "Moonlit Wonders", shelf)
        assert "Never make up" in line and shelf in line
        assert magic_shop_line("Who in town sells magic things?", "Temple", shelf)
        assert magic_shop_line("I order an ale.", "The Black Swan", shelf) == ""


@pytest.mark.parametrize(
    ("said", "plain"),
    [
        (
            '"What else is in that locked case? Show me the best thing and tell me what it costs."',
            True,
        ),
        ('"Who in town sells magic things? I want to buy something that keeps me alive."', True),
        ('"I have eight thousand gold. What have you got for me?"', True),
        ('"Show me the cloak. That is too much, make it cheaper."', False),
        ('"I will give you 1,500 gold for it."', False),
        ("I ask the guard to let me pass.", False),
    ],
)
def test_a_customer_needs_no_dice(said: str, plain: bool) -> None:
    decision = RollDecisionOutput(requires_roll=True, ability="Charisma", skill="Persuasion", dc=15,
                                  reason="", narration="")  # fmt: skip
    assert _a_customer(decision, said) is plain


# --- And on the way home --------------------------------------------------------------------------


def test_a_name_says_nothing_of_the_hour() -> None:
    told = (
        "As you step out of Moonlit Wonders and into the light drizzle, a cloaked figure approaches you. "
        '"Cora Thistledown," they say, "I know where the old ship lies, and what is under it."'
    )
    assert in_its_time(told, "I walk home.", "Day 150, afternoon") == told
    night = "The street lies moonlit and still. A cat crosses the road, and somebody coughs in a doorway."
    assert "moonlit" not in in_its_time(night, "I walk home.", "Day 150, afternoon")


def test_nobody_knows_yet_how_the_candles_do() -> None:
    out = (("Brother Aldous", "Candles for the Temple", 5000, 156),)
    line = money_out_line("Brother Aldous, how are my candles doing?", out)
    assert "5,000 gp put in" in line and "day 156" in line and "no profit" in line
    assert money_out_line("I go to bed.", out) == ""
