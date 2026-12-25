"""Paying the price that was asked, and money offered in vain."""

from __future__ import annotations

import asyncio
import json

import pytest
from sqlmodel import Session, select

from dndllm26.db.models import Character, Turn
from dndllm26.game.campaigns import build_campaign_context
from dndllm26.game.paying import SOLD_LINE, not_taken, price_paid, price_to_name, short_of_money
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


@pytest.mark.parametrize(
    ("move", "says"),
    [
        (
            "I buy a fat leg of mutton from a butcher and carry it to the lair.",
            "a chunk of meat 3 sp",
        ),
        ("I buy rope and a torch.", "rope costs 1 gp"),
        ("I order an ale.", "an ale 4 cp"),
        ("I quickly buy a healing potion.", "healing potion costs 50 gp"),
        ("I'd like to buy flowers for her.", "everyday price"),
        ("I buy the mill.", "everyday price"),
        ("I turn round and go back to the bazaar first to buy a new rapier.", "rapier costs 25 gp"),
        ("I look for somebody to buy my map.", ""),
        (
            "With 98 gold I need a rapier and some leather armour.",
            "rapier costs 25 gp, leather armor costs 10 gp",
        ),
        ("I'm looking for a longsword. What does one cost?", "longsword costs 15 gp"),
        ("I want to talk to the smith about his daughter.", ""),
        ("Do you want to buy a map?", ""),
        ("I ask what he buys.", ""),
        ("I buy the brewery.", ""),
        ("I buy it for 5 silver.", ""),
        ("If he agrees I buy it later.", ""),
        ('"I buy hearts," I joke.', ""),
    ],
)
def test_nothing_is_free(engine, move: str, says: str) -> None:
    with Session(engine) as session:
        context = _context(session, told="The street is busy tonight.")
        line = price_to_name(move, context)
        assert says in line if says else line == ""
        if says:
            assert line in build_dm_prompt(context, move, [])[1]


def test_a_price_already_named_is_the_price(engine) -> None:
    with Session(engine) as session:
        assert price_to_name("I buy the stall.", _context(session)) == ""


NESSA = (
    "Nessa Underhill greets you. “The debtor still owes me interest, which amounts to an additional 40 gold "
    "pieces,” she says. “If he can catch up, it would be a relief.”"
)


def test_what_is_owed_and_paid_is_settled(engine) -> None:
    from dndllm26.game.paying import settled_line

    move = (
        "I put another 40 gold on her desk from my own purse. \"That's the interest. Forty and forty: the man "
        "owes you nothing any more, Nessa. Please write 'paid' under it.\""
    )
    with Session(engine) as session:
        context = _context(session, NESSA)
        assert price_paid(move, context) == 4_000
        assert "owed" in settled_line(move, context) and SOLD_LINE != settled_line(move, context)
        assert settled_line(move, context) in build_dm_prompt(context, move, [])[1]
        assert (
            price_paid("I put 20 gold on her desk. Is that enough for the interest?", context) == 0
        )
        assert price_paid("I put the letter on her desk.", context) == 0
    with Session(engine) as session:
        assert settled_line("Deal! I pay Marlon 200 gold.", _context(session)) == SOLD_LINE


def test_a_debt_is_remembered_longer_than_a_price(engine) -> None:
    from dndllm26.game.paying import settled_line

    move = (
        "Perfect, everybody's here! I press 40 gold into the man's hand. He puts it on the barrel himself: the "
        'forty he borrowed and the forty interest, all of it paid. "There, Nessa."'
    )
    with Session(engine) as session:
        cid = _ready(session)
        hero = session.exec(select(Character).where(Character.campaign_id == cid)).one()
        hero.inventory_json = json.dumps(["420 gp"])
        session.add(hero)
        for told in (NESSA, "The debtor closes the door.", "Nan hands you an apple for 2 cp.",
                     "“He’s behind on his interest,” Nessa insists."):  # fmt: skip
            session.add(Turn(campaign_id=cid, speaker="DM", content=told))
            session.commit()
        context = build_campaign_context(session, cid, turn_limit=10)
        assert price_paid(move, context) == 4_000
        assert "owed" in settled_line(move, context)
        assert price_paid(move.replace("40", "15"), context) == 0
        assert price_paid("I press 60 gold into her hand for the interest.", context) == 6_000


MINT = (
    "You nod, feeling a sense of satisfaction as you hand over the 75,000 gold pieces, securing the lease for the Mint. "
    "Orsolya takes the gold."
)
FOR_THE_MINT = '"Orsolya, Fenwick has told me everything. You can take 75,000 of mine for the lease, or 75,000 gold for nothing."'


def test_telling_everything_empties_no_purse(engine) -> None:
    """37,852 gp in the purse, 75,000 asked: all of it went, and there was no Mint for it."""
    from dndllm26.game.coins import settle_payments

    assert settle_payments(["75000 gp"], MINT, FOR_THE_MINT, 37_852_00) == ([], "")
    assert settle_payments(
        ["90 gp"], "You hand her everything you have.", "I give her all my gold.", 80_00
    )[0] == ["90 gp"]
    assert settle_payments(
        ["75000 gp"], "The robber takes your purse and is gone. He stole it all.", "", 80_00
    )[0]


def test_an_offer_above_the_purse_waits_for_the_money(engine) -> None:
    from dndllm26.game.paying import offers_too_much

    with Session(engine) as session:
        context = _context(session, purse="37852 gp")
        told = offers_too_much(FOR_THE_MINT, context)
        assert (
            "offers 75,000 gp and has 37,852 gp" in told
            and told in build_dm_prompt(context, FOR_THE_MINT, [])[1]
        )
        assert offers_too_much('"You can have 30,000 gold for the lease."', context) == ""
        assert offers_too_much("Is 75,000 gold a fair price?", context) == ""


def test_the_player_hears_that_nothing_was_paid(engine) -> None:
    from dndllm26.db.models import Character, Turn
    from dndllm26.game.play import _apply_inventory
    from dndllm26.game.types import WorldUpdate
    from sqlmodel import select
    from tests.game.test_fortunes import _rich

    with Session(engine) as session:
        cid, hero = _rich(session, "37852 gp")
        update = WorldUpdate(
            location="Mint",
            objective="o",
            summary="s",
            choices=(),
            items_lost=("75000 gp",),
            said=FOR_THE_MINT,
        )
        _apply_inventory(session, cid, update, MINT)
        session.flush()
        said = session.exec(select(Turn.content).where(Turn.speaker == "System")).all()
        assert any("hasn't got 75,000 gp (the purse holds 37,852 gp)" in line for line in said)
        assert "37852 gp" in session.get(Character, hero.id).inventory_json
