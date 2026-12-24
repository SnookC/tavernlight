"""Going a whole day and night without a long rest calls for a Constitution save against exhaustion."""

from __future__ import annotations

import json

from sqlmodel import Session, select

from dndllm26.db.models import Character, Turn
from dndllm26.game.clock import advance_clock, current_time, sleep_until_morning
from tests.game.test_clock import _ready


def _conditions(session: Session, campaign_id: int) -> list[list[str]]:
    rows = session.exec(select(Character).where(Character.campaign_id == campaign_id)).all()
    for row in rows:
        session.refresh(row)
    return [json.loads(row.conditions_json) for row in rows]


def _next_day(session: Session, campaign_id: int) -> None:
    advance_clock(session, campaign_id, "night")
    advance_clock(session, campaign_id, "dawn")


def test_one_night_without_rest_is_fine_but_two_call_for_a_save(engine, monkeypatch) -> None:
    from dndllm26.game import fatigue

    class Ones:
        def randint(self, _low: int, _high: int) -> int:
            return 1

    monkeypatch.setattr(fatigue, "FATIGUE_DIE", Ones())
    with Session(engine) as session:
        campaign_id = _ready(session)
        _next_day(session, campaign_id)
        assert current_time(session, campaign_id)[0] == 2
        assert all("exhausted" not in c for c in _conditions(session, campaign_id))
        _next_day(session, campaign_id)
        assert all("exhausted" in c for c in _conditions(session, campaign_id))
        notes = [
            t.content for t in session.exec(select(Turn).where(Turn.speaker == "System")).all()
        ]
        assert sum("without a long rest" in note for note in notes) == 1
        _next_day(session, campaign_id)  # another day, another (harder) save
        notes = [
            t.content for t in session.exec(select(Turn).where(Turn.speaker == "System")).all()
        ]
        assert sum("without a long rest" in note for note in notes) == 2


def test_a_long_rest_resets_the_count(engine) -> None:
    with Session(engine) as session:
        campaign_id = _ready(session)
        _next_day(session, campaign_id)
        sleep_until_morning(session, campaign_id)  # day 3, rested
        _next_day(session, campaign_id)  # day 4
        assert all("exhausted" not in c for c in _conditions(session, campaign_id))


def test_an_old_save_starts_counting_from_now(engine) -> None:
    from dndllm26.game.clock import _set

    with Session(engine) as session:
        campaign_id = _ready(session)
        _set(session, campaign_id, 9, "evening")  # a save from before this rule, never rested
        _next_day(session, campaign_id)  # day 10
        assert all("exhausted" not in c for c in _conditions(session, campaign_id))
