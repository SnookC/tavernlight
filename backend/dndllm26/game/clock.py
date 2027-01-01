"""The world clock: in-game days and the time of day, kept as game events."""

from __future__ import annotations

import json
import re
from datetime import datetime

from sqlmodel import Session, select

from dndllm26.game.one_look import remembered
from dndllm26.db.models import GameEvent

TIMES = ("dawn", "morning", "afternoon", "evening", "night")
# Weighted like a temperate year: mostly fair, sometimes wet, rarely wild.
WEATHER = (
    ("clear skies", 30),
    ("overcast", 22),
    ("a light breeze and scattered clouds", 14),
    ("light rain", 14),
    ("thick fog", 8),
    ("heavy rain", 6),
    ("a thunderstorm", 4),
    ("biting cold wind", 2),
)


@remembered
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

    from dndllm26.game.elixirs import hours_pass

    before = current_time(session, campaign_id)[0]
    add_event(session, campaign_id, "clock", {"day": day, "time": time})
    hours_pass(session, campaign_id)
    from dndllm26.game.wild_shape import time_passes

    time_passes(session, campaign_id)
    session.flush()
    if day > before:
        from dndllm26.game.chase import let_go

        let_go(session, campaign_id)  # whoever ran yesterday is over the hills
        from dndllm26.game.bastions.house import days_pass

        days_pass(session, campaign_id, day)
        from dndllm26.game.ventures import come_home

        come_home(session, campaign_id, day)
        from dndllm26.game.holdings import week_passes
        from dndllm26.game.proposals import collect_debts

        week_passes(session, campaign_id, before, day)
        from dndllm26.game.realm.rule import weeks_pass

        weeks_pass(session, campaign_id, before, day)
        from dndllm26.game.hirelings import wages

        wages(session, campaign_id, before, day)
        collect_debts(session, campaign_id, day)
        from dndllm26.game.owing import come_for_it

        come_for_it(session, campaign_id, day)
        from dndllm26.game.plagues import dawns, wears_off

        dawns(session, campaign_id, before, day)
        wears_off(session, campaign_id, day)
        from dndllm26.game.lairs import it_stirs

        it_stirs(session, campaign_id, day)
        from dndllm26.game.progression import drop_errands

        drop_errands(session, campaign_id)
        from dndllm26.game.nemesis import days_go_by

        days_go_by(session, campaign_id, before, day)
        from dndllm26.game.evening.feasts import announce

        announce(session, campaign_id)


def advance_clock(session: Session, campaign_id: int, time_of_day: str) -> None:
    """Move to the reported time of day; going 'back' round the clock means a new day began."""
    time = time_of_day.strip(" .").casefold()
    if time not in TIMES:
        return
    day, now = current_time(session, campaign_id)
    if time == now:
        return
    back = TIMES.index(now) - TIMES.index(time)
    if back == 1:
        return  # "evening" just after "night" is the GM's slip, not a whole day going by
    if back > 1:
        from dndllm26.game.fatigue import new_day_without_rest

        new_day_without_rest(session, campaign_id, day, day + 1)
        day += 1
    _set(session, campaign_id, day, time)
    from dndllm26.game.open_air import out_in_it

    out_in_it(session, campaign_id)


_WHEN = tuple(
    (re.compile(rf"\b(?:at|until|till|by|around|before|after|this|wait for(?: the)?|toward) ?(?:the )?(?:{said})\b", re.I), time)
    for said, time in (
        ("midnight|night|nightfall|dark", "night"), ("dawn|sunrise|first light|daybreak", "dawn"),
        ("morning", "morning"), ("noon|midday|afternoon", "afternoon"),
        ("dusk|sunset|sundown|evening", "evening"),
    )
) + (
    (re.compile(r"\btonight\b", re.I), "evening"),
    (re.compile(
        r"\b(?:after (?:hours|closing(?: time)?|lights[- ]out)|under (?:the )?cover of (?:night|dark(?:ness)?)|"
        r"in the (?:dead|middle) of the night)\b", re.I), "night"),
)  # fmt: skip
_ONLY_TALK = re.compile(
    r"\?|\b(?:ask\w*|tell|promise\w*|plan\w*|will|should|if|when|usually|every|last|yesterday|happened|"
    r"about|look\w* at)\b", re.I,
)  # fmt: skip


_THROUGH = re.compile(
    r"\b(?:all|the whole|the entire|throughout the|through the) (?P<when>day|evening|night|morning|afternoon)\b",
    re.I,
)
_BY_THEN = {"day": "evening", "evening": "evening", "night": "night", "morning": "afternoon",
            "afternoon": "evening"}  # fmt: skip


def time_in_words(action: str) -> str:
    """ "At midnight I climb onto the stage": the time a move happens at, or ''."""
    for sentence in re.split(r"(?<=[.!?:])\s+", re.sub(r"[\"“][^\"”]*[\"”]", " ", action)):
        through = _THROUGH.search(sentence)
        if through and "?" not in sentence and not _ONLY_TALK.search(sentence[: through.start()]):
            return _BY_THEN[through["when"].casefold()]
        if _ONLY_TALK.search(sentence):
            continue
        for words, time in _WHEN:
            if words.search(sentence):
                return time
    return ""


WEARS_ON = 9  # moves in one time of day; going somewhere counts for three


def day_wears_on(session: Session, campaign_id: int, *, walked: bool = False) -> str:
    """Stories forget the time, and it stays morning for thirty moves. After enough of them the day
    moves on by itself, as far as night; sleeping is the player's to choose. A road takes hours, and so
    the day moves on at once for whoever has `walked` one. Returns the new time."""
    day, now = current_time(session, campaign_id)
    if now == TIMES[-1]:
        return ""
    since = session.exec(
        select(GameEvent.id)
        .where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == "clock")
        .order_by(GameEvent.id.desc())  # type: ignore[union-attr]
    ).first()
    events = session.exec(
        select(GameEvent.event_type, GameEvent.payload_json)
        .where(
            GameEvent.campaign_id == campaign_id,
            GameEvent.id > (since or 0),  # type: ignore[operator]
            GameEvent.event_type.in_(["player_action", "choices_updated"]),  # type: ignore[attr-defined]
        )
        .order_by(GameEvent.id)
    ).all()
    places = [
        str(json.loads(payload).get("location", "")) for kind, payload in events
        if kind == "choices_updated"
    ]  # fmt: skip
    trips = sum(1 for before, after in zip(places, places[1:], strict=False) if before != after)
    moves = sum(1 for kind, _payload in events if kind == "player_action")
    if moves + 2 * trips < WEARS_ON and not walked:
        return ""
    later = TIMES[TIMES.index(now) + 1]
    _set(session, campaign_id, day, later)
    from dndllm26.game.open_air import out_in_it

    out_in_it(session, campaign_id)
    return later


def set_since(session: Session, campaign_id: int, when: datetime) -> bool:
    """Whether the clock has moved since then: a move that ends in bed has set it already, and "not
    tonight" says nothing about the morning after."""
    return (
        session.exec(
            select(GameEvent.id).where(
                GameEvent.campaign_id == campaign_id, GameEvent.event_type == "clock",
                GameEvent.created_at >= when,
            )
        ).first() is not None
    )  # fmt: skip


def sleep_until_morning(session: Session, campaign_id: int) -> None:
    from dndllm26.game.fatigue import mark_rested

    day, _now = current_time(session, campaign_id)
    _set(session, campaign_id, day + 1, "morning")
    mark_rested(session, campaign_id, day + 1)


def weather_for(campaign_id: int, day: int) -> str:
    """The same weather all day, rolled once per campaign day."""
    import hashlib

    roll = int(hashlib.sha256(f"{campaign_id}:{day}".encode()).hexdigest(), 16) % 100
    for weather, weight in WEATHER:
        if roll < weight:
            return weather
        roll -= weight
    return WEATHER[0][0]


def clock_label(session: Session, campaign_id: int) -> str:
    day, time = current_time(session, campaign_id)
    return f"Day {day}, {time}"


def fresh_day(session: Session, campaign_id: int) -> bool:
    """True when the day has turned and the GM has not narrated since: the world should move on."""
    from dndllm26.db.models import Turn

    events = session.exec(
        select(GameEvent)
        .where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == "clock")
        .order_by(GameEvent.id.desc())  # type: ignore[union-attr]
        .limit(2)
    ).all()
    if not events:
        return False
    latest = json.loads(events[0].payload_json)
    before = json.loads(events[1].payload_json) if len(events) > 1 else {"day": 1}
    if int(latest.get("day", 1)) <= int(before.get("day", 1)):
        return False
    narrated = session.exec(
        select(Turn.id).where(
            Turn.campaign_id == campaign_id,
            Turn.speaker == "DM",
            Turn.created_at >= events[0].created_at,
        )
    ).first()
    return narrated is None
