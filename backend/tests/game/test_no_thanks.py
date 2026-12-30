"""No means no, also to a guard with a map."""

from __future__ import annotations

import pytest
from sqlmodel import Session, select

from dndllm26.db.models import Quest, Turn
from dndllm26.game.campaigns import add_event, build_campaign_context
from dndllm26.game.no_thanks import lets_it_lie, turns_down
from dndllm26.game.prompts import build_dm_prompt
from tests.game.test_holdings import _rich

GUARD = '"Security isn\'t my trade, sir, I run a counting house." I say goodbye to the guard and have a big breakfast.'


@pytest.mark.parametrize(
    ("said", "no"),
    [
        (GUARD, True),
        ("No, thanks. I'd rather not.", True),
        ("I politely decline and walk home.", True),
        ("I turn the job down.", True),
        ("“I’m not going down there,” I say. “Find somebody else.”", True),
        ("I refuse to give up and keep pushing.", False),
        ("Isn't it my business?", False),
        ("I take the job.", False),
        ("I say hello to the guard.", False),
        ("I ask why nobody goes there.", False),
    ],
)
def test_what_counts_as_no(said: str, no: bool) -> None:
    assert turns_down(said) is no


def test_the_gm_is_told_and_the_quest_goes(engine) -> None:
    with Session(engine) as session:
        cid, _hero = _rich(session, "10 gp")
        world = build_campaign_context(session, cid, turn_limit=5)
        assert "That is final" in build_dm_prompt(world, GUARD, [])[1]
        assert "That is final" not in build_dm_prompt(world, "I follow the guard.", [])[1]
        add_event(session, cid, "player_action", {"content": "I tell Greta."})
        for title in ("Old Business", "Guard the Bank"):
            session.add(Quest(campaign_id=cid, title=title, objective=title))
        add_event(session, cid, "quest_started", {"title": "Guard the Bank"})
        add_event(session, cid, "player_action", {"content": GUARD})
        session.flush()
        active = list(session.exec(select(Quest).where(Quest.campaign_id == cid)))
        assert lets_it_lie(session, cid, active) == "Guard the Bank"
        session.flush()
        left = [one.title for one in session.exec(select(Quest).where(Quest.campaign_id == cid))]
        assert "Old Business" in left and "Guard the Bank" not in left
        assert any("leave it be" in one.content for one in session.exec(select(Turn)))


ALDOUS = (
    "Brother Aldous greets you with a warm smile. “With 5,000 gold pieces, you can secure the contract.”\n\nHe hands "
    "you a ledger. It shows a steady income from temple donations, with a projected profit of 500 gold pieces per week."
)


def test_a_question_doesnt_open_the_purse(engine) -> None:
    from dndllm26.game.coins import money_left

    said = (
        "I visit Brother Aldous. 5,000 gold is a lot for candles. What do I get for it, and when?"
    )
    assert not money_left(said, ALDOUS)
    assert money_left(said, "You count out 5,000 gold pieces.")
    assert money_left("I pay him 5,000 gold. When do I get it back?", "He nods.")


def test_give_it_back_is_no_deal(engine) -> None:
    from dndllm26.game.deals import close_in_words
    from dndllm26.game.no_thanks import holds_back
    from dndllm26.game.ventures import ventures_view

    with Session(engine) as session:
        cid, hero = _rich(session, "20000 gp")
        offer = ventures_view(session, cid)["offers"][0]
        first = offer["who"]
        back = f'"{first}, please give me back my 100 gold. I want to sleep on it."'
        assert holds_back(back) and close_in_words(session, cid, back) == ""
        assert "20000 gp" in hero.inventory_json
        assert not holds_back("I give the boy his hat back and buy a rope.")
        assert close_in_words(session, cid, f"I put 100 gold into {first}'s plan.") != ""
