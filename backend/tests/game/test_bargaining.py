"""Haggling in the player's own words is a Charisma (Persuasion) check."""

from __future__ import annotations

import asyncio
import json
from dataclasses import replace

import pytest
from sqlmodel import Session, select

from dndllm26.db.models import Character, Quest, Turn
from dndllm26.game.bargaining import bargain, bargain_line
from dndllm26.game.campaigns import build_campaign_context
from dndllm26.game.offers import note_offers
from dndllm26.game.rules import decide_roll
from dndllm26.game.world import _errands
from tests.game.test_gm_quests import _ready
from tests.game.test_paying import _context

VESPERA = "Vespera Vale smiles. “For the amulet, I would offer you fifteen thousand gold pieces. It’s a fair price.”"


def _selling(session: Session):
    cid = _ready(session)
    hero = session.exec(select(Character).where(Character.campaign_id == cid)).one()
    hero.inventory_json = json.dumps(["amulet", "50 gp"])
    hero.level = 19
    session.add(hero)
    session.add(Turn(campaign_id=cid, speaker="DM", content=VESPERA))
    note_offers(session, cid, VESPERA, "What would you give me for the amulet?", ["Vespera Vale"])
    session.commit()
    return cid


@pytest.mark.parametrize(("move", "dc"), [
    ("“Make it eighteen thousand and we shake hands right now,” I say with a smile.", 15),
    ("I want 16,000 gold for it.", 10),
    ("“How about 22,000 gold?”", 20),
    ("“I say thirty thousand, or no deal.”", 25),
    ("“Give me 100,000 gold!”", 0),  # no smile is that good
    ("“Fifteen thousand it is. Deal!”", 0),
    ("I ask her what she wants with it.", 0),
])  # fmt: skip
def test_asking_more_than_was_offered(engine, move: str, dc: int) -> None:
    with Session(engine) as session:
        cid = _selling(session)
        deal = bargain(move, build_campaign_context(session, cid, turn_limit=5))
        assert (deal.dc if deal else 0) == dc
        assert deal is None or (deal.selling and deal.who == "Vespera Vale")


@pytest.mark.parametrize(("move", "dc"), [
    ("I offer him 180 gold for the stall.", 15),
    ("“I'll give you 100 gold and not a copper more.”", 25),
    ("“How about 20 gold?”", 0),
    ("“200 is a bit much. I give you 160 in gold today, and you stay on.”", 15),
    ("I pay the 200 gold.", 0),
    ("I give the beggar at the door 5 gold.", 0),
])  # fmt: skip
def test_offering_less_than_was_asked(engine, move: str, dc: int) -> None:
    with Session(engine) as session:
        deal = bargain(move, _context(session))
        assert (deal.dc if deal else 0) == dc


def test_a_sum_in_the_story_is_no_price(engine) -> None:
    with Session(engine) as session:
        told = "The chest holds a total of ten thousand gold pieces. Ral’s eyes widen."
        assert bargain("I'll give Ral half of it, 5,000 gold.", _context(session, told)) is None


def test_the_dice_decide_and_no_referee_is_asked(engine) -> None:
    class Nobody:
        utility_model = "none"

        async def chat_structured(self, *_args, **_kwargs):
            raise AssertionError("nobody needs to be asked")

    move = "“Make it eighteen thousand and we have a deal.”"
    with Session(engine) as session:
        context = build_campaign_context(session, _selling(session), turn_limit=5)
        decision = asyncio.run(decide_roll(Nobody(), context, move))
        assert decision.requires_roll and decision.skill == "Persuasion" and decision.dc == 15
        assert decision.reason == "Getting 18,000 gp instead of 15,000 gp."
        assert "agrees to 18,000 gp" in bargain_line(move, context, won=True)
        assert "15,000 gp is still what they say" in bargain_line(move, context, won=False)


def test_a_refusal_isnt_rolled_again_at_once(engine) -> None:
    move = "“Make it eighteen thousand and we have a deal.”"
    with Session(engine) as session:
        cid = _selling(session)
        session.add(Turn(campaign_id=cid, speaker="Roll", content="Charisma (Persuasion): 1d20+5 -> "
                         "[2] +5 = 7 vs DC 15: failure"))  # fmt: skip
        session.commit()
        context = build_campaign_context(session, cid, turn_limit=5)
        assert bargain(move, context) is None
        assert "still what they say" in bargain_line(move, context, won=False)


def test_a_quest_nobody_speaks_of_stops_being_suggested(engine) -> None:
    with Session(engine) as session:
        cid = _ready(session)
        session.add(
            Quest(campaign_id=cid, title="Investigate the boulder", objective="Who pushed it?")
        )
        session.commit()
        fresh = build_campaign_context(session, cid, turn_limit=5).world
        assert "Investigate the boulder." in _errands(fresh)
        for number in range(45):
            session.add(Turn(campaign_id=cid, speaker="DM", content=f"The sea is grey. {number}"))
        session.commit()
        later = build_campaign_context(session, cid, turn_limit=5).world
        assert "Investigate the boulder" in later.quiet_quests
        assert "Investigate the boulder." not in _errands(later)
        session.add(Turn(campaign_id=cid, speaker="Player", content="What about that boulder?"))
        session.commit()
        again = build_campaign_context(session, cid, turn_limit=5).world
        assert (
            "Investigate the boulder" not in again.quiet_quests
            and "Investigate the boulder." in _errands(replace(again))
        )


def test_a_price_to_be_paid_afterwards_is_paid_afterwards() -> None:
    from dndllm26.game.bargaining import bargain_line

    said = '"Five hundred? You get it when I have seen the cache, Ral, and not before."'
    assert "no coin changes hands" in bargain_line(said, None, won=True)  # type: ignore[arg-type]
