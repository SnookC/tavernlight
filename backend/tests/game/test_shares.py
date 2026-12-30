"""A part of somebody else's business earns too, when the hero has paid for it."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session, select

from dndllm26.db.models import Character
from dndllm26.game.campaigns import add_event
from dndllm26.game.holdings import (
    bought_in_story,
    found_again,
    holdings_view,
    owned,
    without_titles,
)
from dndllm26.game.shares import share_in, title_for
from tests.game.party import make_party

ASKS = 'Hadrak Goldvein opens the door. "One share costs 10,000 gold pieces, and it pays 250 gold pieces a week."'
PAYS = (
    'I heave a bag onto his scale and count out ten thousand gold pieces. "One share in the Silver Vein, please, '
    'Mr. Goldvein, and I want it in writing."'
)
SIGNED = (
    'Hadrak Goldvein grunts as he sets the bag on the scale. "Here’s the contract," he says. "Sign this, and you’re a '
    'part of the Silver Vein." You sign the document. "You’ll receive 250 gold pieces a week from now on. Welcome to '
    'the Silver Vein, Cora Thistledown."'
)


def _rich(session: Session) -> tuple[int, Character]:
    from dndllm26.db.models import Turn

    cid = make_party(session)
    hero = session.exec(select(Character).where(Character.campaign_id == cid)).first()
    assert hero
    hero.inventory_json = json.dumps(["rope", "25000 gp", "share in the silver vein"])
    session.add(hero)
    session.add(Turn(campaign_id=cid, speaker="DM", content=ASKS))
    session.commit()
    return cid, hero


def test_a_share_is_bought_and_brings_what_was_said(engine) -> None:
    with Session(engine) as session:
        cid, hero = _rich(session)
        line = bought_in_story(session, cid, PAYS, SIGNED, ["10000 gp"])
        assert "A Share in the Silver Vein is yours" in line and "250 gp" in line
        view = holdings_view(session, cid)
        mine = next(one for one in view["owned"] if one["title"] == "A Share in the Silver Vein")
        assert mine["weekly"] == 250 and view["weekly"] == 250
        assert json.loads(hero.inventory_json) == [
            "rope",
            "25000 gp",
        ]  # it's on the books, not in the pack
        assert without_titles(session, cid, ["share in the Silver Vein", "pen"]) == ["pen"]
        again = bought_in_story(session, cid, PAYS, SIGNED, ["10000 gp"])
        assert "A Second Share in the Silver Vein" in again and len(owned(session, cid)) == 2


def test_the_seller_sends_the_money(engine) -> None:
    from dndllm26.db.models import NpcMemory
    from dndllm26.game.shares import who_sells

    with Session(engine) as session:
        cid, _hero = _rich(session)
        for name in ("Elara Voss", "Hadrak Goldvein"):
            session.add(NpcMemory(campaign_id=cid, name=name))
        session.commit()
        assert (
            who_sells(session, cid, f"{PAYS} {SIGNED} Elara Voss is waiting outside.")
            == "Hadrak Goldvein"
        )


def test_nobody_promises_more_than_money_earns(engine) -> None:
    with Session(engine) as session:
        cid, _hero = _rich(session)
        told = SIGNED.replace("250 gold pieces", "nine thousand gold pieces")
        assert "about 500 gp" in bought_in_story(session, cid, PAYS, told, ["10000 gp"])


@pytest.mark.parametrize(
    ("said", "told", "paid"),
    [
        (
            PAYS,
            'Hadrak shakes his head. "Come back with twenty thousand, and it\'s yours."',
            "10000 gp",
        ),
        (PAYS, SIGNED, "5 gp"),
        (
            "I give Ral a third of the treasure.",
            "He is a happy man. It's yours and his now.",
            "300 gp",
        ),
        ("What does a share in the Silver Vein cost?", SIGNED, "30 gp"),
    ],
)
def test_what_is_no_share(engine, said: str, told: str, paid: str) -> None:
    with Session(engine) as session:
        cid, _hero = _rich(session)
        assert bought_in_story(session, cid, said, told, [paid]) == "" and owned(session, cid) == []


def test_a_share_bought_in_an_older_version_is_found_again(engine) -> None:
    from dndllm26.db.models import Turn

    with Session(engine) as session:
        cid, hero = _rich(session)
        session.add(Turn(campaign_id=cid, speaker="Player", content=PAYS))
        session.flush()
        add_event(session, cid, "player_action", {"content": PAYS})
        session.add(Turn(campaign_id=cid, speaker="DM", content=SIGNED))
        session.flush()
        add_event(
            session,
            cid,
            "inventory_changed",
            {"gained": ["share in the silver vein"], "lost": ["10000 gp"]},
        )
        add_event(session, cid, "player_action", {"content": "I go home."})
        session.flush()
        assert "A Share in the Silver Vein is yours" in found_again(session, cid)
        assert (
            found_again(session, cid) == ""
            and "share in the silver vein" not in hero.inventory_json
        )


def test_what_a_share_is_in() -> None:
    assert share_in("I buy half of his brewery.") == "the Brewery"
    assert share_in("I buy a stake in the Golden Goose for 400 gold.") == "the Golden Goose"
    assert share_in("Half of the gold is yours, Ral.") == ""
    assert (
        title_for("the Brewery", ["A Share in the Brewery", "The Mint"])
        == "A Second Share in the Brewery"
    )
