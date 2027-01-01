"""Quests that have gone quiet. A storyteller opens one for every odd boulder, and a hundred scenes later
it still turns up in the scenery. What nobody has said a word about for a long while is put away, and
so is the looking into something that belongs to the hero by now. It stays in the Journal, and can be
taken up again."""

from __future__ import annotations

import re

from sqlmodel import Session, col, select

from dndllm26.core.errors import ConflictError, NotFoundError
from dndllm26.db.models import Quest, Turn, now_utc
from dndllm26.game.evening.common import keep, latest

ASIDE = "quests_aside"
AFTER = 80  # turns: the player's moves and the GM's scenes together
_COMMON = frozenset(
    "investigate trouble about secure contract search explore discover uncover return deliver find "
    "where which their there temple market tavern house street mystery matter quest".split()
)


def _words(title: str) -> list[str]:
    return [
        word for word in re.findall(r"[a-z]{4,}", title.casefold().replace("'s", ""))
        if word not in _COMMON
    ]  # fmt: skip


def is_mine(session: Session, campaign_id: int, title: str, objective: str = "") -> str:
    """The hero's own property that a quest is about: the Amber Fleet, once it's Cora's fleet."""
    from dndllm26.game.holdings import owned

    told = f"{title} {objective}".casefold()
    for place, _bad in owned(session, campaign_id):
        name = re.sub(r"^(?:the|a|an) ", "", place.title.casefold())
        if len(name) > 4 and re.search(rf"\b{re.escape(name)}\b", told):
            return place.title
    return ""


def aside(session: Session, campaign_id: int) -> list[int]:
    """The ids of the quests in the drawer. The quest itself is closed, as a failed one is; that it
    isn't lost is written down here."""
    return [int(one) for one in latest(session, campaign_id, ASIDE).get("ids", [])]


def put_away(session: Session, campaign_id: int) -> list[str]:
    """The titles that were put away just now. No commit."""
    from dndllm26.game.adventure_store import is_story_quest
    from dndllm26.game.jobs import open_jobs
    from dndllm26.game.mysteries import mysteries

    working = {str(one["title"]) for one in open_jobs(session, campaign_id)}
    known = {title for title, one in mysteries(session, campaign_id).items() if one.found}
    resting = [
        quest for quest in session.exec(
            select(Quest).where(Quest.campaign_id == campaign_id, Quest.status == "active")
        ).all()
        if quest.title not in working and quest.title not in known
        and quest.title != "Answer the opening call"
        and not is_story_quest(session, campaign_id, quest.title)
    ]  # fmt: skip
    if not resting:
        return []
    lately = session.exec(
        select(Turn.content, Turn.created_at)
        .where(Turn.campaign_id == campaign_id, col(Turn.speaker).in_(["Player", "DM"]))
        .order_by(col(Turn.id).desc())
        .limit(AFTER)
    ).all()
    since = lately[-1][1] if len(lately) == AFTER else None
    told = " ".join(content for content, _when in lately).casefold()
    lines, gone = [], []
    for quest in resting:
        words = _words(quest.title)
        if place := is_mine(session, campaign_id, quest.title, quest.objective):
            lines.append(f"“{quest.title}” is put away: {place} is yours.")
        elif since is not None and quest.created_at < since and words and not any(
            re.search(rf"\b{re.escape(word)}", told) for word in words
        ):  # fmt: skip
            lines.append(
                f"Nobody has said a word about “{quest.title}” for a long while. It's put away."
            )
        else:
            continue
        quest.status, quest.updated_at = "failed", now_utc()
        session.add(quest)
        gone.append(quest)
    if lines:
        note = f"{' '.join(lines)} The Journal has it, should you want it back."
        session.add(Turn(campaign_id=campaign_id, speaker="System", content=note))
        drawer = [*aside(session, campaign_id), *(one.id or 0 for one in gone)]
        keep(session, campaign_id, ASIDE, {"ids": drawer[-40:]})
    return [one.title for one in gone]


def take_up(session: Session, campaign_id: int, quest_id: int) -> dict[str, object]:
    """Back among the open ones, and not quiet again for a good while."""
    from dndllm26.game.progression import _require_idle, playable_campaign

    playable_campaign(session, campaign_id)
    _require_idle(session, campaign_id)
    quest = session.get(Quest, quest_id)
    if not quest or quest.campaign_id != campaign_id:
        raise NotFoundError("Quest not found.")
    drawer = aside(session, campaign_id)
    if quest.id not in drawer:
        raise ConflictError("That one isn't put away.")
    quest.status, quest.created_at = "active", now_utc()
    session.add(quest)
    keep(session, campaign_id, ASIDE, {"ids": [one for one in drawer if one != quest.id]})
    session.add(
        Turn(campaign_id=campaign_id, speaker="System", content=f"Taken up again: {quest.title}.")
    )
    session.commit()
    return {"id": quest.id, "title": quest.title, "status": quest.status}
