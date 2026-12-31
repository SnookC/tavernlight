"""A ship bought in the story is a ship."""

from __future__ import annotations

import pytest
from sqlmodel import Session, select

from dndllm26.db.models import Quest, Turn
from dndllm26.game.deals import close_in_words
from dndllm26.game.market import purse_copper
from dndllm26.game.ships import voyage
from tests.game.party import protagonist
from tests.game.test_ships import harbour


@pytest.fixture
def session(engine):
    with Session(engine) as one:
        yield one


OFFER = (
    "Anselm Grey stands near the edge of the docks. “Cora Thistledown, I have a proposition for you,” he says. “There's a ship for "
    "sale, the *Seafarer's Promise*. It's not a new vessel, but it's sturdy. I'm asking 15,000 gold pieces for it, and I'll throw in "
    "a full load of cargo if you act quickly.”"
)
YES = "What a lovely name! I walk once around the Seafarer's Promise, and then I shake Anselm's hand: 15,000 gold pieces, she's mine."


def _told(session: Session, cid: int, *scenes: str) -> None:
    for one in scenes:
        session.add(Turn(campaign_id=cid, speaker="DM", content=one))
        session.commit()


def test_she_is_mine(session) -> None:
    cid = harbour(session)
    _told(session, cid, OFFER)
    session.add(Quest(campaign_id=cid, title="Ship Deal", objective="Negotiate the price."))
    hero = protagonist(session, cid)
    hero.inventory_json = '["rope", "60000 gp", "full load of cargo", "ship\'s papers"]'
    session.commit()
    line = close_in_words(session, cid, YES)
    session.commit()
    ship = voyage.read(session, cid)
    assert ship and ship["name"] == "the Seafarer's Promise" and ship["hull"] == "sailing_ship"
    assert ship["cargo"] and sum(one["paid"] for one in ship["cargo"]) <= 5_000
    assert purse_copper(protagonist(session, cid)) == 45_000 * 100
    assert (
        "cargo" not in protagonist(session, cid).inventory_json
        and "papers" not in protagonist(session, cid).inventory_json
    )
    assert "Seafarer's Promise" in line and "15,000 gp" in line and "In her hold" in line
    assert session.exec(select(Quest.status).where(Quest.title == "Ship Deal")).one() == "complete"
    assert close_in_words(session, cid, YES) == ""  # one is enough


@pytest.mark.parametrize(
    "said",
    [
        "I ask Anselm how old she is.",
        "I buy a round of drinks for the crew of the ship.",
        "I pay for passage on the ship.",
        "Maybe I'll buy her, if the price is right.",
        "I buy her for 9,000 gold and not a copper more.",
        "Is it a deal?",
        "I don't want to buy the ship.",
    ],
)
def test_and_when_she_isnt(session, said: str) -> None:
    cid = harbour(session)
    _told(session, cid, OFFER)
    close_in_words(session, cid, said)
    assert voyage.read(session, cid) is None
    assert purse_copper(protagonist(session, cid)) == 60_000 * 100


def test_a_ship_for_a_song_has_something_wrong_with_her(session) -> None:
    cid = harbour(session)
    _told(
        session, cid, "“A galley for sale,” whispers a man in a hat. “Yours for 500 gold pieces.”"
    )
    line = close_in_words(session, cid, "Deal! I'll take her for 500 gold.")
    assert voyage.read(session, cid) is None and "30,000 gp" in line
    assert purse_copper(protagonist(session, cid)) == 60_000 * 100


def test_a_boat_is_a_boat(session) -> None:
    cid = harbour(session)
    _told(session, cid, "“The boat's for sale,” says the ferryman. “3,000 gold.”", "He waits.")
    close_in_words(session, cid, "I buy the boat.")
    ship = voyage.read(session, cid)
    assert ship and ship["hull"] == "keelboat" and not ship["cargo"]


def test_nowhere_near_the_water(session) -> None:
    cid = harbour(session, place="The Gilded Otter, a tavern")
    _told(session, cid, OFFER)
    close_in_words(session, cid, YES)
    assert voyage.read(session, cid) is None


def _abroad(session: Session) -> int:
    cid = harbour(session)
    voyage.buy(session, cid, "sailing_ship")
    state = voyage.read(session, cid)
    state["port"], state["cargo"] = (
        "isle_of_bells",
        [{"good": "copper", "count": 20, "paid": 10_000}],
    )
    voyage._put(session, cid, state)
    voyage._moves_to(session, cid, "The harbour at the Isle of Bells")
    return cid


def test_the_storyteller_knows_what_the_copper_is_worth(session) -> None:
    cid = _abroad(session)
    line = voyage.line_for(session, cid)
    assert "10 tons of copper, which fetches about 1" in line and "no other sum" in line
    voyage._moves_to(session, cid, "The monastery")
    assert "In her hold" in voyage.line_for(session, cid)
    assert "sells 10 tons of copper" in close_in_words(
        session, cid, "I sell the brothers my copper."
    )
    assert "In her hold" not in voyage.line_for(session, cid)


@pytest.mark.parametrize(
    ("said", "scene", "sold"),
    [
        ("I sell the brothers all my copper.", "", True),
        ("Deal! It's yours, Rusk.", "“I'll take the copper,” says Rusk.", True),
        ("Deal! I'll have the soup.", "“Soup for two coppers?” asks the cook.", False),
        ("Will you buy my copper? What would I get if I sell it?", "", False),
        ("I don't want to sell the copper here.", "", False),
        ("I sell my old rope.", "", False),
    ],
)
def test_cargo_sold_in_words(session, said: str, scene: str, sold: bool) -> None:
    cid = _abroad(session)
    if scene:
        _told(session, cid, scene)
    before = purse_copper(protagonist(session, cid))
    line = close_in_words(session, cid, said)
    after = purse_copper(protagonist(session, cid))
    assert (after - before > 9_000 * 100) is sold and ("sells 10 tons of copper" in line) is sold
    assert bool(voyage.read(session, cid)["cargo"]) is not sold
