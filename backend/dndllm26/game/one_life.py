"""One life: what's told is told, and when it's over, it's over. Whoever wants to play like that takes a vow at the
beginning, and nobody can take it back, which is the point of it."""

from __future__ import annotations

from typing import Any

from sqlmodel import Session

from dndllm26.core.errors import ConflictError
from dndllm26.game.evening.common import hero_of, keep, latest

VOW = "one_life"
STANDS = "One life: what's told is told."


def vowed(session: Session, campaign_id: int) -> bool:
    return bool(latest(session, campaign_id, VOW))


def may_vow(session: Session, campaign_id: int) -> bool:
    """Only somebody who has nothing behind them yet."""
    from dndllm26.game.history import fallen_heroes

    hero = hero_of(session, campaign_id)
    return (
        hero is not None
        and hero.level == 1
        and not vowed(session, campaign_id)
        and not any(one.role == "protagonist" for one in fallen_heroes(session, campaign_id))
    )


def vow(session: Session, campaign_id: int) -> None:
    from dndllm26.db.models import Turn
    from dndllm26.game.clock import current_time

    if vowed(session, campaign_id):
        return
    if not may_vow(session, campaign_id):
        raise ConflictError("It's too late for that. The vow belongs to the first level.")
    hero = hero_of(session, campaign_id)
    keep(session, campaign_id, VOW, {"day": current_time(session, campaign_id)[0]}, alone=True)
    session.add(Turn(campaign_id=campaign_id, speaker="System", content=f"{hero.name if hero else 'The hero'} has one life. Nothing's taken back from now on."))  # fmt: skip
    session.commit()


def over(session: Session, campaign_id: int) -> bool:
    """The hero's dead, and nobody else will carry it on. (A friend with a diamond still may.)"""
    from dndllm26.game.history import needs_successor

    return vowed(session, campaign_id) and needs_successor(session, campaign_id)


def view(session: Session, campaign_id: int) -> dict[str, Any]:
    from dndllm26.game.clock import current_time

    told = latest(session, campaign_id, VOW)
    days = current_time(session, campaign_id)[0] - int(told.get("day", 1)) + 1 if told else 0
    return {"vowed": bool(told), "may": not told and may_vow(session, campaign_id), "days": days}
