"""What playing Cora to a million gold pieces turned up, the second half of it."""

from __future__ import annotations

from datetime import timedelta

import pytest
from sqlmodel import Session

from dndllm26.db.models import Turn, now_utc
from dndllm26.game import jobs, rules
from dndllm26.game.campaigns import build_campaign_context
from dndllm26.game.clock import current_time, day_wears_on
from dndllm26.game.road import check_note, walked_since
from tests.game.test_jobs import _in, _town


@pytest.fixture
def session(engine):
    with Session(engine) as one:
        yield one


def test_a_road_takes_hours(session) -> None:
    """Four roads in one night: to a treasure, to a granary, to a dragon, and home."""
    cid = _town(session)
    assert current_time(session, cid) == (1, "morning")
    day_wears_on(session, cid)
    assert current_time(session, cid) == (1, "morning")
    before = now_utc() - timedelta(seconds=5)
    assert not walked_since(session, cid, before)
    session.add(Turn(campaign_id=cid, speaker="System", content=check_note(4, False)))
    session.flush()
    assert walked_since(session, cid, before)
    day_wears_on(session, cid, walked=True)
    assert current_time(session, cid) == (1, "afternoon")
    for _road in range(5):
        day_wears_on(session, cid, walked=True)
    assert current_time(session, cid) == (1, "night"), "sleeping is the player's to choose"


def _job(pay: int, risk: str = "No fighting expected") -> dict[str, object]:
    return {
        "key": "letter", "title": "The Hoard with Streets", "who": "Auremax", "role": "a dragon", "pitch": "Come.", "pay": pay,
        "spot": "a city of gold under a mountain", "done": "Auremax has been beaten at a game", "twist": "Bored.", "foes": "", "risk": risk,
    }  # fmt: skip


def test_a_dragon_isnt_beaten_at_chess_by_an_ordinary_roll(session) -> None:
    """Four hundred thousand gold for one Investigation check, DC 15."""
    cid = _town(session, 20)
    jobs.give(session, cid, _job(400_000), milestone=1)
    assert jobs.least_dc(session, cid) == 0, "not in the inn"
    _in(session, cid, "City of gold under a mountain")
    assert jobs.least_dc(session, cid) == 25
    assert build_campaign_context(session, cid, turn_limit=6).world.least_dc == 25


@pytest.mark.parametrize(("risk", "least"), [("Dangerous", 20), ("May come to a fight", 0)])
def test_a_dangerous_job_is_hard(session, risk, least) -> None:
    cid = _town(session, 5)
    jobs.give(session, cid, _job(200, risk), milestone=1)
    _in(session, cid, "City of gold under a mountain")
    assert jobs.least_dc(session, cid) == least


def test_hiding_stays_what_the_book_says(session) -> None:
    from dndllm26.game.schemas import RollDecisionOutput

    cid = _town(session, 20)
    jobs.give(session, cid, _job(400_000), milestone=1)
    _in(session, cid, "City of gold under a mountain")
    context = build_campaign_context(session, cid, turn_limit=6)
    for skill, ability, action, dc in (
        ("Investigation", "Intelligence", "I play the dragon at chess, as cleverly as I can.", 25),
        ("Persuasion", "Charisma", "I ask it to let me win.", 25),
        ("Stealth", "Dexterity", "I sneak past the sleeping dragon.", 15),
    ):
        said = RollDecisionOutput(requires_roll=True, ability=ability, skill=skill, dc=15)
        assert rules.dc_here(said, action, context) == dc
