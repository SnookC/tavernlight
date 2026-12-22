"""The world clock: in-game days and the time of day, kept as game events."""

from __future__ import annotations

import json

from sqlmodel import Session, select

from dndllm26.db.models import GameEvent

TIMES = ("dawn", "morning", "afternoon", "evening", "night")


def current_time(session: Session, campaign_id: int) -> tuple[int, str]:
    payload = session.exec(
        select(GameEvent.payload_json)
        .where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == "clock")
        .order_by(GameEvent.id.desc())  # type: ignore[union-attr]
    ).first()
    if payload is None:
        return 1, "morning"
    data = json.loads(payload)
    time = str(data.get("time", "morning"))
    return max(1, int(data.get("day", 1))), time if time in TIMES else "morning"


def _set(session: Session, campaign_id: int, day: int, time: str) -> None:
    from dndllm26.game.campaigns import add_event

    add_event(session, campaign_id, "clock", {"day": day, "time": time})
    session.flush()


def advance_clock(session: Session, campaign_id: int, time_of_day: str) -> None:
    """Move to the reported time of day; going 'back' round the clock means a new day began."""
    time = time_of_day.strip(" .").casefold()
    if time not in TIMES:
        return
    day, now = current_time(session, campaign_id)
    if time == now:
        return
    if TIMES.index(time) < TIMES.index(now):
        day += 1
    _set(session, campaign_id, day, time)


def sleep_until_morning(session: Session, campaign_id: int) -> None:
    day, _now = current_time(session, campaign_id)
    _set(session, campaign_id, day + 1, "morning")


def clock_label(session: Session, campaign_id: int) -> str:
    day, time = current_time(session, campaign_id)
    return f"Day {day}, {time}"
