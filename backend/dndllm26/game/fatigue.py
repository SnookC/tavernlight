"""A whole day and night without a long rest leaves the party exhausted until they rest."""

from __future__ import annotations

import json

from sqlmodel import Session, col, select

from dndllm26.db.models import Character, GameEvent, Turn

REST_EVENT = "long_rest_day"


def mark_rested(session: Session, campaign_id: int, day: int) -> None:
    from dndllm26.game.campaigns import add_event

    add_event(session, campaign_id, REST_EVENT, {"day": day})


def _last_rest_day(session: Session, campaign_id: int, today: int) -> int:
    payload = session.exec(
        select(GameEvent.payload_json)
        .where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == REST_EVENT)
        .order_by(col(GameEvent.id).desc())
    ).first()
    if payload is None:
        # Saves from before this rule start counting from now.
        mark_rested(session, campaign_id, today)
        return today
    return int(json.loads(payload).get("day", today))


def new_day_without_rest(session: Session, campaign_id: int, old_day: int, new_day: int) -> None:
    """Called when the clock turns over without sleep."""
    if new_day - _last_rest_day(session, campaign_id, old_day) < 2:
        return
    tired = []
    for character in session.exec(
        select(Character).where(Character.campaign_id == campaign_id)
    ).all():
        conditions = json.loads(character.conditions_json or "[]")
        if character.current_hp <= 0 or "exhausted" in conditions:
            continue
        character.conditions_json = json.dumps([*conditions, "exhausted"])
        session.add(character)
        tired.append(character.name)
    if tired:
        session.add(
            Turn(
                campaign_id=campaign_id,
                speaker="System",
                content=(
                    f"A day and a night without a long rest: {', '.join(tired)} "
                    f"{'is' if len(tired) == 1 else 'are'} exhausted (disadvantage on checks, "
                    "-2 to attacks) until the party takes a long rest."
                ),
            )
        )
