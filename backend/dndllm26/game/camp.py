"""Campfire talk: after a long rest, the next scene opens with a companion opening up a little.

Companions take turns, so over a campaign each one gets to share their past, worries and hopes.
"""

from __future__ import annotations

from sqlmodel import Session, col, select

from dndllm26.db.models import Character, Turn

REST_MARK = "completes a long rest"


def camp_companion(session: Session, campaign_id: int) -> str:
    """The companion who talks by the fire, if the party has rested since the GM last spoke."""
    turns = session.exec(
        select(Turn)
        .where(Turn.campaign_id == campaign_id, col(Turn.speaker).in_(["DM", "System"]))
        .order_by(col(Turn.id).desc())
        .limit(20)
    ).all()
    rested = False
    for turn in turns:
        if turn.speaker == "DM":
            break
        if REST_MARK in turn.content:
            rested = True
            break
    if not rested:
        return ""
    from dndllm26.game.bonds import fresh_talk

    if fresh_talk(session, campaign_id):
        return ""  # somebody has spoken already, and the game knows what they said
    companions = [
        character
        for character in session.exec(
            select(Character)
            .where(Character.campaign_id == campaign_id, Character.role != "protagonist")
            .order_by(col(Character.id))
        ).all()
        if character.current_hp > 0
    ]
    if not companions:
        return ""
    rests = session.exec(
        select(Turn.id).where(
            Turn.campaign_id == campaign_id,
            Turn.speaker == "System",
            col(Turn.content).contains(REST_MARK),
        )
    ).all()
    return companions[(len(rests) - 1) % len(companions)].name
