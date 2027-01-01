"""An old score doesn't have to end in blood."""

from __future__ import annotations

import json

import pytest
from sqlmodel import Session, select

from dndllm26.core.errors import ConflictError
from dndllm26.db.models import Turn, WorldState
from dndllm26.game import combat, nemesis
from dndllm26.game.clock import _set, current_time
from dndllm26.game.deals import close_in_words
from dndllm26.game.market import purse_copper
from dndllm26.game.nemesis import NAMES, is_she
from tests.game.party import protagonist
from tests.game.test_bones import Dice
from tests.game.test_nemesis import begin, calm  # noqa: F401


@pytest.fixture
def session(engine):
    with Session(engine) as one:
        yield one


def at_her_door(session: Session, *, gold: int = 2000) -> int:
    cid = begin(session)
    hero = protagonist(session, cid)
    hero.inventory_json = json.dumps(["longsword", f"{gold} gp"])
    session.add(hero)
    nemesis._write(session, cid, "made", name="Vessa", first="Vessa", kind="bandit", day=3, lessons=[],
                   why="is the mother of somebody you killed", said="Word from the road.")  # fmt: skip
    nemesis._write(session, cid, "asked", day=5, hideout="Crow's Nest Farm", said="")
    state = session.exec(select(WorldState).where(WorldState.campaign_id == cid)).one()
    state.current_location = "Crow's Nest Farm"
    session.add(state)
    _set(session, cid, 9, "morning")
    session.commit()
    return cid


def test_peace_with_money(session) -> None:
    cid = at_her_door(session)
    seen = nemesis.view(session, cid)
    assert seen["price"] == 500 and seen["listens"]
    said = nemesis.make_peace(session, cid, 500, Dice(15))
    assert "lets it go" in said and nemesis.current(session, cid) is None
    assert purse_copper(protagonist(session, cid)) == 1500 * 100
    assert nemesis.view(session, cid)["ended"] == "truce"


def test_no_peace_today(session) -> None:
    cid = at_her_door(session)
    said = nemesis.make_peace(session, cid, 500, Dice(6))
    assert "shakes her head, and pushes the money back" in said
    assert purse_copper(protagonist(session, cid)) == 2000 * 100
    assert not nemesis.view(session, cid)["listens"]
    with pytest.raises(ConflictError, match="heard enough"):
        nemesis.make_peace(session, cid, 0, Dice(20))
    _set(session, cid, current_time(session, cid)[0] + 1, "morning")
    assert "lets it go" in nemesis.make_peace(session, cid, 0, Dice(20))


def test_badly_said(session) -> None:
    cid = at_her_door(session)
    assert "reaches behind the door" in nemesis.make_peace(session, cid, 0, Dice(2))
    assert combat.active_encounter(session, cid) is not None


def test_not_from_afar_and_not_on_credit(session) -> None:
    cid = at_her_door(session, gold=100)
    with pytest.raises(ConflictError, match="hasn't got it"):
        nemesis.make_peace(session, cid, 500)
    state = session.exec(select(WorldState).where(WorldState.campaign_id == cid)).one()
    state.current_location = "The market"
    session.add(state)
    session.commit()
    with pytest.raises(ConflictError, match="aren't here"):
        nemesis.make_peace(session, cid, 0)


def test_peace_in_words(session, monkeypatch) -> None:
    from dndllm26.game import plain_checks

    monkeypatch.setattr(plain_checks, "_d20", lambda *_: 19)
    cid = at_her_door(session)
    session.add(
        Turn(
            campaign_id=cid,
            speaker="DM",
            content="“A fair sum,” she says. “Five hundred gold pieces, and I'll consider it done.”",
        )
    )
    session.commit()
    assert close_in_words(session, cid, "Is that a deal?") == ""
    assert close_in_words(session, cid, "I give her 5 gold pieces.") == ""
    line = close_in_words(session, cid, "I pay her the sum, and I tell her again how sorry I am.")
    assert "lets it go" in line and purse_copper(protagonist(session, cid)) == 1500 * 100


def test_she_and_he(session) -> None:
    cid = at_her_door(session)
    assert "Vessa (a woman: she, her)" in nemesis.line_for(session, cid)
    assert "500 gp and a true word" in nemesis.line_for(session, cid)
    assert set(nemesis._HERS) <= set(NAMES)
    kin = nemesis.current(session, cid)
    kin.first, kin.why = "Rusk", "is the brother of somebody you killed"
    assert not is_she(kin)
    kin.why = "ran from you"
    assert not is_she(kin)


def test_peace_is_made_at_her_door_though_the_market_is_near(session, monkeypatch) -> None:
    """Played on the PC: the money went, and the game still thought that the hero stood at the market."""
    from dndllm26.game import campaigns, plain_checks
    from dndllm26.game.deals import peace_at_the_door

    monkeypatch.setattr(plain_checks, "_d20", lambda *_: 19)
    monkeypatch.setattr("dndllm26.game.places.lately", lambda *_: ["The Grand Bazaar, a market"])
    cid = at_her_door(session)
    said = (
        "I give her the five hundred gold pieces and tell her that I'm truly sorry about her son."
    )
    with campaigns.as_if_in_town(session, cid, said, [], near=True) as there:
        assert there and close_in_words(session, cid, said) == "", "nobody hates anybody there"
    assert "lets it go" in peace_at_the_door(session, cid, said)
