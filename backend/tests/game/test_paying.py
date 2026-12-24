"""Paying the price that was asked, and money offered in vain."""

from __future__ import annotations

import asyncio
import json

import pytest
from sqlmodel import Session, select

from dndllm26.db.models import Character, Turn
from dndllm26.game.campaigns import build_campaign_context
from dndllm26.game.paying import SOLD_LINE, not_taken, price_paid, short_of_money
from dndllm26.game.prompts import build_dm_prompt
from dndllm26.game.rules import decide_roll
from tests.game.test_gm_quests import _ready

MARLON = (
    "Marlon explains that the stall earns him around 50 gold pieces a week. He is willing to sell it "
    "for 200 gold pieces. “It’s a good deal for someone with your ambition,” he says."
)


def _context(session: Session, told: str = MARLON, purse: str = "420 gp"):
    cid = _ready(session)
    hero = session.exec(select(Character).where(Character.campaign_id == cid)).one()
    hero.inventory_json = json.dumps([purse])
    session.add(hero)
    session.add(Turn(campaign_id=cid, speaker="DM", content=told))
    session.commit()
    return build_campaign_context(session, cid, turn_limit=5)


@pytest.mark.parametrize(("move", "copper"), [
    ("Deal! I pay Marlon 200 gold and I buy his spice stall. Please show me how you run it.", 20_000),
    ("Deal. I'll take it.", 20_000),
    ("I count out two hundred gold pieces and buy the stall.", 20_000),
    ("I offer him 150 gold for the stall.", 0),
    ("I'll buy it for 150 gold.", 0),
    ("I'll take it if you throw in the pepper, instead of more gold.", 0),
    ("Would he take a deal at 200 gold?", 0),
    ("I look at the stall.", 0),
])  # fmt: skip
def test_the_price_asked_is_the_price_paid(engine, move: str, copper: int) -> None:
    with Session(engine) as session:
        context = _context(session)
        assert price_paid(move, context) == copper
        assert (SOLD_LINE in build_dm_prompt(context, move, [])[1]) == bool(copper)


def test_no_check_and_no_referee_for_a_fair_price(engine) -> None:
    class Referee:
        utility_model = "helper"

        async def chat_structured(self, *_args, **_kwargs):
            raise AssertionError("nobody needs to ask")

    with Session(engine) as session:
        context = _context(session)
        decision = asyncio.run(decide_roll(Referee(), context, "Deal! I pay Marlon 200 gold."))  # type: ignore[arg-type]
        assert not decision.requires_roll


def test_without_the_money_or_a_price_it_isnt_a_sale(engine) -> None:
    with Session(engine) as session:
        assert price_paid("I pay 200 gold.", _context(session, purse="90 gp")) == 0
        assert price_paid("I pay 200 gold.", _context(session, "Marlon nods.")) == 0
        for_you = "“I’ll give you 40 gold for the vial,” she says."
        assert price_paid("Deal!", _context(session, for_you)) == 0


@pytest.mark.parametrize(("told", "left"), [
    ("Marlon’s smile falters. “You need more experience first.”", []),
    ("Marlon takes the gold and laughs. “Fool.”", ["200 gp"]),
    ("“I’ll take your money another day,” he says.", []),
    ("He pockets the coins and turns away.", ["200 gp"]),
])  # fmt: skip
def test_money_offered_in_vain_stays(told: str, left: list[str]) -> None:
    assert not_taken(["200 gp"], told) == left
    assert not_taken(["lantern"], told) == ["lantern"]


def test_nobody_buys_with_money_they_havent_got(engine) -> None:
    with Session(engine) as session:
        context = _context(session, purse="95 gp")
        move = "I pay Bertrand 200 gold for his stall. Deal!"
        assert "whole purse holds 95 gp" in short_of_money(move, context)
        assert short_of_money(move, context) in build_dm_prompt(context, move, [])[1]
        assert short_of_money("I pay him 90 gold.", context) == ""
        assert short_of_money("Will you take 200 gold?", context) == ""
        assert short_of_money("I promise I will pay you 200 gold.", context) == ""
