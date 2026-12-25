"""What a secret is worth, and what it isn't."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session, select

from dndllm26.db.models import Turn
from dndllm26.game.campaigns import build_campaign_context
from dndllm26.game.clock import sleep_until_morning
from dndllm26.game.play import _apply_inventory
from dndllm26.game.prompts import build_dm_prompt
from dndllm26.game.talk_money import most_for_talk, selling_news, worth_of_talk
from dndllm26.game.text import scene_ideas
from dndllm26.game.types import WorldUpdate
from tests.game.test_holdings import _rich

GOAT = "I tell the Banker another secret: the baker's goat knocked over the fruit stall. What will he pay for that one?"
PAYS = (
    "The Banker of Nine Doors nods. “A valuable piece of information,” he says. “I will reward you with 5,000 gold "
    "pieces for uncovering this mischief.” He counts out the coins and hands them to you."
)


@pytest.mark.parametrize(
    ("said", "news"),
    [
        (GOAT, True),
        ("I have a secret to trade.", True),
        ("I'll sell you some information about the mayor.", True),
        ("Here's a tip: the bridge is out.", True),
        ("I buy a loaf of bread.", False),
        ("I sell my sword to the smith.", False),
        ("I look for the secret door.", False),
    ],
)
def test_what_counts_as_selling_news(said: str, news: bool) -> None:
    assert selling_news(said) is news


def test_nobody_pays_five_thousand_for_a_goat(engine) -> None:
    with Session(engine) as session:
        cid, hero = _rich(session, "10 gp")
        hero.level = 1
        kept, note = worth_of_talk(session, cid, ["5000 gp", "quill"], PAYS, GOAT, 1)
        assert kept == ["quill", "25 gp"] and "25 gp" in note
        # Once a day: the next secret gets a thank you.
        kept, note = worth_of_talk(session, cid, ["10 gp"], PAYS, GOAT, 1)
        assert kept == [] and "today" in note
        told = build_dm_prompt(build_campaign_context(session, cid, turn_limit=5), GOAT, [])[1]
        assert "Nobody pays for any more news today" in told
        sleep_until_morning(session, cid)
        told = build_dm_prompt(build_campaign_context(session, cid, turn_limit=5), GOAT, [])[1]
        assert "25 gp at the very most" in told
        assert worth_of_talk(session, cid, ["10 gp"], PAYS, GOAT, 1) == (["10 gp"], "")


def test_other_money_is_left_alone(engine) -> None:
    with Session(engine) as session:
        cid, _hero = _rich(session, "10 gp")
        for said, told in (
            ("I open the chest.", "The secret of the old chest: 300 gold pieces."),
            ("I sell my ring.", "She counts out 300 gold pieces for the ring."),
            (
                "I tell him my secret and ask for my winnings.",
                "He pays you 300 gold, your winnings.",
            ),
        ):
            assert worth_of_talk(session, cid, ["300 gp"], told, said, 1) == (["300 gp"], ""), said
    assert [most_for_talk(level) for level in (1, 5, 11, 20)] == [25, 100, 250, 500]


def test_the_purse_gets_what_the_note_says(engine) -> None:
    with Session(engine) as session:
        cid, hero = _rich(session, "10 gp")
        hero.level = 5
        update = WorldUpdate(
            location="The Bank", objective="", summary="", choices=(), items_gained=("5000 gp",), said=GOAT
        )  # fmt: skip
        _apply_inventory(session, cid, update, PAYS)
        assert json.loads(hero.inventory_json) == ["110 gp"]
        lines = [one.content for one in session.exec(select(Turn).where(Turn.speaker == "System"))]
        assert any("as much as anybody pays for news" in line for line in lines)


def test_a_name_with_a_particle_stays_whole() -> None:
    assert scene_ideas("Yusuf al-Sadar smiles and pours tea.")[0] == (
        "Talk some more with Yusuf al-Sadar."
    )
