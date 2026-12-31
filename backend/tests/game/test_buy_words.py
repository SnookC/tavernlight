""" "I buy four jars of saffron": at the market's price, and not for a song."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session, select

from dndllm26.db.models import Character, Turn, WorldState
from dndllm26.game import trade_goods
from dndllm26.game.buy_words import only_asks_price, trade_in_words
from dndllm26.game.market import purse_copper
from dndllm26.game.play import _apply_inventory
from dndllm26.game.types import WorldUpdate
from tests.game.test_holdings import _rich


def _at_market(session: Session, gold: str = "2000 gp", *pack: str) -> tuple[int, Character]:
    cid, hero = _rich(session, gold)
    hero.inventory_json = json.dumps([gold, *pack])
    hero.level = 20  # a small market has more than one jar for somebody with a name
    state = session.exec(select(WorldState).where(WorldState.campaign_id == cid)).one()
    state.current_location = "Grand Bazaar"
    session.add_all([hero, state])
    session.commit()
    return cid, hero


def _update(said: str, gained=(), lost=()) -> WorldUpdate:
    return WorldUpdate(
        location="Grand Bazaar", objective="", summary="", choices=(),
        items_gained=tuple(gained), items_lost=tuple(lost), said=said,
    )  # fmt: skip


@pytest.mark.parametrize(
    ("move", "gets"),
    [
        ("I buy a rope and two torches.", {"rope": 1, "torch": 2}),
        ("I want to buy 40 arrows from the fletcher, please.", {"arrows": 40}),
        ("“I'll take the longsword,” I say, and smile.", {"longsword": 1}),
        ("I buy a few healing potions for the road.", {"healing potion": 3}),
        ("I order an explorer's pack.", {"bedroll": 1, "torch": 10, "rations": 10}),
        (
            "I hug Eli, buy a long rope and two lanterns, and walk up to the lighthouse.",
            {"rope": 1, "hooded lantern": 2},
        ),
        ("I go in, buy a short sword, and leave.", {"shortsword": 1}),
        ("What does a rope cost? I want to buy one.", {}),
        ("Should I buy a rope?", {}),
        ("I buy the rope for 2 cp.", {}),  # that's haggling
        ("I buy the whole town a drink.", {}),
    ],
)
def test_what_a_move_buys(engine, move: str, gets: dict[str, int]) -> None:
    from dndllm26.game.inventory import parse_entry

    with Session(engine) as session:
        cid, hero = _at_market(session)
        before = purse_copper(hero)
        traded = trade_in_words(session, cid, move)
        pack = dict(filter(None, map(parse_entry, json.loads(hero.inventory_json))))
        assert {name: pack.get(name) for name in gets} == gets
        assert bool(traded.lines) is bool(gets) and (purse_copper(hero) < before) is bool(gets)


def test_saffron_costs_what_saffron_costs(engine) -> None:
    move = "I buy 4 jars of saffron from him and go to the Second-Best Inn."
    told = "Bertram smiles as you hand over 30 gold pieces for the four jars of saffron."
    with Session(engine) as session:
        cid, hero = _at_market(session)
        price = trade_goods.prices(session, cid)["jar of saffron"].buy
        turn = Turn(campaign_id=cid, speaker="Player", content=move)
        session.add(turn)
        session.flush()
        traded = trade_in_words(session, cid, move, turn, ["Second-Best Inn"])
        assert "saffron (4)" in traded.lines[0] and turn.content == move
        assert purse_copper(hero) == 200_000 - 4 * price
        # The scene tells of it again, with a sum of its own.
        _apply_inventory(session, cid, _update(move, ["4 jars of saffron"], ["30 gp"]), told)
        assert purse_copper(hero) == 200_000 - 4 * price
        assert "jar of saffron (4)" in hero.inventory_json
        # And back again, for a little less.
        turn.content = "I look around the bazaar."
        sold = trade_in_words(session, cid, "I sell all my saffron.")
        assert "sells jar of saffron (4)" in sold.lines[0]
        assert "saffron" not in hero.inventory_json and purse_copper(hero) < 200_000


def test_what_is_too_dear_is_said_to_the_gm(engine) -> None:
    with Session(engine) as session:
        cid, hero = _at_market(session, "10 gp")
        traded = trade_in_words(session, cid, "I buy plate armor.")
        assert traded.lines == () and "1,500 gp" in traded.note and "no credit" in traded.note
        assert purse_copper(hero) == 1000


def test_the_net_under_it(engine) -> None:
    told = "He hands you four jars of saffron, and you count out 30 gold pieces."
    said = "Give me four jars of the yellow stuff, my friend."
    with Session(engine) as session:
        cid, hero = _at_market(session)
        price = 4 * trade_goods.prices(session, cid)["jar of saffron"].buy
        _apply_inventory(session, cid, _update(said, ["4 jars of saffron"], ["30 gp"]), told)
        assert purse_copper(hero) == 200_000 - price and "saffron" in hero.inventory_json
    with Session(engine) as session:
        cid, hero = _at_market(session, "100 gp")
        _apply_inventory(session, cid, _update(said, ["4 jars of saffron"], ["30 gp"]), told)
        assert purse_copper(hero) == 10_000 and "saffron" not in hero.inventory_json


def test_a_question_sells_nothing(engine) -> None:
    said = "I show my 4 jars of saffron to a spice dealer. What will he give me for all four?"
    told = (
        "“I will offer you 450 gold pieces.” He counts out the gold pieces and hands them to you."
    )
    assert only_asks_price(said) and not only_asks_price("How much? 50? Deal!")
    with Session(engine) as session:
        cid, hero = _at_market(session, "100 gp", "jar of saffron (4)")
        _apply_inventory(session, cid, _update(said, ["450 gp"], ["4 jars of saffron"]), told)
        assert purse_copper(hero) == 10_000 and "jar of saffron (4)" in hero.inventory_json
        # Gold in a chest is no sale.
        chest = "I open the chest. How much gold is in it?"
        _apply_inventory(session, cid, _update(chest, ["20 gp"]), "You find 20 gold pieces in it.")
        assert purse_copper(hero) == 12_000
