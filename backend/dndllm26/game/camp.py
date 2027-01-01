"""Talk after a long rest: the next scene opens with a companion opening up a little, by the fire
out in the wild and over breakfast in town.

Companions take turns, so over a campaign each one gets to share their past, worries and hopes. And
what they talk about goes round too: left to itself, a small storyteller tells of the same first
Fire Bolt every morning.
"""

from __future__ import annotations

from sqlmodel import Session, col, select

from dndllm26.db.models import Character, Turn

REST_MARK = "completes a long rest"

ABOUT = (
    "something that happened to them as a child, and what they made of it",
    "somebody they miss, and what that somebody would say now",
    "what they made of the last thing that the party went through",
    "something they've noticed about the hero, and have been meaning to mention",
    "what they'd do with more money than they could count",
    "a dream they've just had, and don't like",
    "the worst meal they've ever been grateful for",
    "something they're afraid of, which they make light of",
    "how they came by something they carry",
    "a job they had once, and why it ended",
    "a small complaint that they've been saving up",
    "what they'd like to be told at the end of it all",
    "somebody they once wronged, and haven't written to",
    "a habit of the hero's that they've caught",
    "a place they'd go back to, if it's still there",
    "what the town (or the wild) sounds like to them when they can't sleep",
)


def _rests(session: Session, campaign_id: int) -> int:
    return len(session.exec(
        select(Turn.id).where(
            Turn.campaign_id == campaign_id,
            Turn.speaker == "System",
            col(Turn.content).contains(REST_MARK),
        )
    ).all())  # fmt: skip


def camp_companion(session: Session, campaign_id: int) -> str:
    """The companion who talks, if the party has rested since the GM last spoke."""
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
    return companions[(_rests(session, campaign_id) - 1) % len(companions)].name


def camp_scene(session: Session, campaign_id: int, talker: str) -> dict[str, str]:
    """Where it's said, and what about: no campfire in the middle of a counting house."""
    if not talker:
        return {}
    from dndllm26.game.clock import current_time
    from dndllm26.game.progression import in_the_wild

    early = current_time(session, campaign_id)[1] in {"dawn", "morning"}
    if in_the_wild(session, campaign_id):
        where = "while the camp is packed up and the fire goes out" if early else "by the campfire"
    else:
        where = "over breakfast" if early else "over something to drink"
    about = ABOUT[(_rests(session, campaign_id) * 7 + campaign_id) % len(ABOUT)]
    return {"camp_where": where, "camp_about": about}
