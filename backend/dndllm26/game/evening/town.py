"""An evening in town, as the app shows it: the feast, the dice table and the pit in one card."""

from __future__ import annotations

import re
from typing import Any

from sqlmodel import Session, col, select

from dndllm26.core.errors import ConflictError
from dndllm26.db.models import Turn
from dndllm26.game.evening import bones, feasts, pit
from dndllm26.game.evening.common import LATE, among_people, hero_of, tell

_DICE = re.compile(
    r"\b(?:play(?:ing)? (?:(?:some|a|the|at|with) )?(?:dice|cards|bones|knucklebones)|dice (?:game|table)|game of (?:dice|cards|"
    r"bones|chance)|gambl\w+|roll (?:the )?(?:dice|bones) (?:with|against)|card (?:game|table)|(?:play|bet|wager)\w* "
    r"[^.!?]{0,30}\b(?:dice|cards)\b)\b", re.I,
)  # fmt: skip
_PIT = re.compile(
    r"\b(?:fighting pit|fight(?:ing)? ring|pit fight\w*|arena|prize fight\w*|fist ?fight(?:s|ing)? for (?:coin|money|gold)|"
    r"bare[- ]knuckle\w*|(?:boxing|wrestling) (?:match|ring))\b", re.I,
)  # fmt: skip


def pastime_line(action: str, there: str) -> str:
    """For the storyteller: a game for money and a bout have rules of their own, and aren't told."""
    if not there:
        return ""
    if _DICE.search(action):
        return (
            f"There is dice for money here, a game called Bones: {there} The game itself plays it, with real coins. Show the table, "
            "who sits at it and a word from one of them. Don't play a round, don't say who wins, and move no money."
        )
    if _PIT.search(action):
        return (
            f"There is a fighting pit in town: {there} The game itself plays the bouts. Show the way there, the crowd or the "
            "board with the names. Don't start a fight, and don't tell how one goes."
        )
    return ""


def when(session: Session, campaign_id: int) -> str:
    """When the table and the pit are open, for whoever is in town; '' anywhere else."""
    from dndllm26.game.clock import current_time

    if not among_people(session, campaign_id):
        return ""
    late = current_time(session, campaign_id)[1] in LATE
    return "it's open now." if late else "it opens in the evening."


def nudge(session: Session, campaign_id: int) -> str:
    """The player has just spoken of dice or of a ring: there is one, with rules and real stakes."""
    said = session.exec(
        select(Turn.content)
        .where(Turn.campaign_id == campaign_id, Turn.speaker == "Player")
        .order_by(col(Turn.id).desc())
    ).first()
    if not said:
        return ""
    return "bones" if _DICE.search(said) else "pit" if _PIT.search(said) else ""


def evening_view(session: Session, campaign_id: int) -> dict[str, Any]:
    from dndllm26.game.clock import current_time

    here = among_people(session, campaign_id)
    return {
        "here": here, "late": current_time(session, campaign_id)[1] in LATE,
        "feast": feasts.view(session, campaign_id), "bones": bones.table(session, campaign_id),
        "pit": pit.view(session, campaign_id), "nudge": nudge(session, campaign_id) if here else "",
    }  # fmt: skip


def wait_for_evening(session: Session, campaign_id: int) -> str:
    from dndllm26.game.clock import advance_clock, current_time
    from dndllm26.game.combat import active_encounter
    from dndllm26.game.progression import _require_idle, playable_campaign

    playable_campaign(session, campaign_id)
    _require_idle(session, campaign_id)
    if active_encounter(session, campaign_id):
        raise ConflictError("Not in the middle of a fight.")
    if not among_people(session, campaign_id):
        raise ConflictError("There's nothing to wait for out here.")
    if current_time(session, campaign_id)[1] in LATE:
        return "It's evening already."
    hero = hero_of(session, campaign_id)
    line = f"{hero.name if hero else 'The hero'} lets the day go by until the lamps are lit."
    tell(session, campaign_id, line)
    advance_clock(session, campaign_id, "evening")
    session.commit()
    return line
