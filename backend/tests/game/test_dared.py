"""Nobody is a better druid for having shoveled snow."""

from __future__ import annotations

from sqlmodel import Session, select

from dndllm26.db.models import Campaign, Quest, Turn
from dndllm26.game.campaigns import add_event
from dndllm26.game.play import _track_quests
from dndllm26.game.types import WorldUpdate
from tests.game.test_jobs import _town

SCENE = "Karl leans on his shovel. “That’s the path cleared,” he says, and behind him the snow lies in two long walls."


def _finish(session: Session, outcome: str | None) -> int:
    cid = _town(session)
    session.add(Quest(campaign_id=cid, title="Clear the path", objective="Clear the path through the snow with Karl.", status="active", milestone_reward=1))  # fmt: skip
    add_event(session, cid, "quest_started", {"title": "Clear the path"})
    session.flush()
    for _ in range(3):
        add_event(session, cid, "player_action", {})
        if outcome:
            add_event(session, cid, "dice_rolled", {"outcome": outcome})
        session.flush()
    before = session.get(Campaign, cid).milestone_points
    _track_quests(
        session, cid,
        WorldUpdate(location="The pass", objective="", summary="", choices=(), said="I shovel", quest_completed="Clear the path"),
        SCENE,
    )  # fmt: skip
    session.flush()
    quest = session.exec(select(Quest).where(Quest.title == "Clear the path")).one()
    assert quest.status == "complete"
    return session.get(Campaign, cid).milestone_points - before


def test_a_milestone_takes_a_risk(engine) -> None:
    with Session(engine) as session:
        assert _finish(session, None) == 0
        assert [
            one
            for one in session.exec(select(Turn.content)).all()
            if "Quest completed: Clear the path." in one
        ]


def test_a_check_that_was_won_is_enough(engine) -> None:
    with Session(engine) as session:
        assert _finish(session, "success") == 1


def test_a_check_that_was_lost_isnt(engine) -> None:
    with Session(engine) as session:
        assert _finish(session, "failure") == 0
