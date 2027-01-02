"""Small database helpers for adventures, shared by routes, deletion and campaigns: guides made
from the player's own PDFs, and the ready-made stories in stories/."""

from __future__ import annotations

import json
import re
from collections.abc import Sequence
from pathlib import PurePath
from typing import Any

from sqlmodel import Session, col, select

from dndllm26.core.errors import ConflictError, NotFoundError
from dndllm26.db.models import (
    AdventureBook,
    AdventureSection,
    Campaign,
    CampaignAdventure,
    Character,
    GameEvent,
    LoreDocument,
    Quest,
    Turn,
    WorldState,
    now_utc,
)
from dndllm26.game.on_paper import unread
from dndllm26.game.story_people import cast, people_lines
from dndllm26.game.stories import BY_NUMBER, STORIES, moods_of, story_of
from dndllm26.game.stories.doorsteps import DOORSTEPS, in_print
from dndllm26.game.stories.first_scenes import FIRST
from dndllm26.game.stories.shape import Foe, Story, muster
from dndllm26.game.types import AdventureSnapshot

OUTLINE_LIMIT = 25


def remove_adventure_guide(session: Session, document_id: int) -> None:
    """Remove a book's guide. Campaigns that played it simply continue without one."""
    for section in session.exec(
        select(AdventureSection).where(AdventureSection.document_id == document_id)
    ).all():
        session.delete(section)
    book = session.get(AdventureBook, document_id)
    if book is not None:
        session.delete(book)


def _notes(section: AdventureSection) -> dict:
    try:
        notes = json.loads(section.notes_json or "{}")
    except ValueError:
        return {}
    return notes if isinstance(notes, dict) else {}


def _strings(value: object) -> tuple[str, ...]:
    return tuple(str(item) for item in value) if isinstance(value, list) else ()


def story_foes(session: Session, campaign_id: int, foes: Sequence[Foe]) -> tuple[str, ...]:
    """Who waits in this part, at a strength this party can take on."""
    from dndllm26.game.catalog import ENEMIES

    levels = list(
        session.exec(select(Character.level).where(Character.campaign_id == campaign_id)).all()
    )
    lines = []
    for foe in foes:
        key, count = muster(foe, sum(levels), len(levels))
        what = f"{count} x {ENEMIES[key]['name']} [{key}]"
        lines.append(f"{foe.name}, {what}: {foe.note}" if foe.name else f"{what}: {foe.note}")
    return tuple(lines)


def _read_already(session: Session, campaign_id: int, index: int, read: str) -> bool:
    """What's read out when the hero arrives is read out once. The first chapter begins with the opening."""
    told = select(Turn.id).where(Turn.campaign_id == campaign_id, Turn.speaker == "DM")
    if index:
        first = max(re.split(r"[“”\"]|(?<=[.!?])\s", in_print(read)), key=len)[:80]
        told = told.where(col(Turn.content).contains(first.strip()))
    return session.exec(told.limit(1)).first() is not None


def _told_lately(session: Session, campaign_id: int) -> str:
    return "\n".join(
        session.exec(
            select(Turn.content).where(Turn.campaign_id == campaign_id, Turn.speaker == "DM")
            .order_by(col(Turn.id).desc()).limit(120)
        ).all()
    )  # fmt: skip


MOVES_TO_ARRIVE = 4


def at_the_doorstep(session: Session, campaign_id: int) -> None:
    """A new chapter has begun, and the hero isn't there yet: the first idea leads there. No commit."""
    link = session.get(CampaignAdventure, campaign_id)
    story = story_of(link.document_id) if link else None
    if link is None or story is None or not link.current_position:
        return
    session.flush()
    move = _story_snapshot(session, campaign_id, link, story).doorstep
    reached = session.exec(
        select(GameEvent).where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == "adventure_part_reached")
        .order_by(col(GameEvent.id).desc())
    ).first()  # fmt: skip
    state = session.exec(select(WorldState).where(WorldState.campaign_id == campaign_id)).first()
    if not move or reached is None or state is None:
        return
    since = session.exec(
        select(Turn.id).where(Turn.campaign_id == campaign_id, Turn.speaker == "DM", col(Turn.created_at) > reached.created_at)
    ).all()  # fmt: skip
    if len(since) > MOVES_TO_ARRIVE:
        return
    ideas = [one for one in json.loads(state.choices_json or "[]") if one != move]
    state.choices_json = json.dumps([move, *ideas[:2]], ensure_ascii=False)
    session.add(state)


def _story_snapshot(
    session: Session, campaign_id: int, link: CampaignAdventure, story: Story
) -> AdventureSnapshot:
    index = min(max(link.current_position, 0), len(story.parts) - 1)
    part = story.parts[index]
    following = story.parts[index + 1] if index + 1 < len(story.parts) else None
    pull = PULLS[adventure_pull(session, campaign_id)]
    read = _read_already(session, campaign_id, index, part.read)
    return AdventureSnapshot(
        book=story.title,
        outline=tuple(one.title for one in story.parts),
        outline_here=index,
        current_title=part.title,
        summary=part.summary,
        npcs=people_lines(story.number, part, _told_lately(session, campaign_id)),
        alive=tuple(name for name, _word, alive in cast(story.number) if alive),
        places=part.places,
        hooks=part.leads,
        secrets=part.secrets,
        read_aloud="" if read else part.read,
        next_title=following.title if following else "",
        turns_off_plot=link.turns_off_plot,
        steer_gently=pull[0],
        steer_strongly=pull[1],
        section_titles=tuple(one.title for one in story.parts),
        checks=part.checks,
        foes=story_foes(session, campaign_id, part.foes),
        treasure=part.treasure,
        ends=part.ends,
        aftermath=following is None,
        opens_with="" if read or not index else in_print(part.read),
        doorstep="" if read or not part.read else DOORSTEPS.get((story.number, index), ""),
        papers=unread(session, campaign_id, story.number, index),
    )


def adventure_snapshot(session: Session, campaign_id: int) -> AdventureSnapshot | None:
    """The GM-only view of where the hero is in their adventure, or None without a usable guide."""
    link = session.get(CampaignAdventure, campaign_id)
    if link is not None and (story := story_of(link.document_id)):
        return _story_snapshot(session, campaign_id, link, story)
    if link is None or session.get(AdventureBook, link.document_id) is None:
        return None
    sections = session.exec(
        select(AdventureSection)
        .where(AdventureSection.document_id == link.document_id)
        .order_by(AdventureSection.position)
    ).all()
    if not sections:
        return None
    index = min(max(link.current_position, 0), len(sections) - 1)
    current = sections[index]
    following = sections[index + 1] if index + 1 < len(sections) else None
    if len(sections) <= OUTLINE_LIMIT:
        shown = list(range(len(sections)))
    else:
        shown = [n for n, section in enumerate(sections) if section.depth == 0][:OUTLINE_LIMIT]
    here = max((n for n in shown if n <= index), default=shown[0] if shown else 0)
    notes = _notes(current)
    document = session.get(LoreDocument, link.document_id)
    return AdventureSnapshot(
        book=PurePath(document.filename).stem if document else "Adventure",
        outline=tuple(sections[n].title for n in shown),
        outline_here=shown.index(here) if here in shown else 0,
        current_title=current.title,
        summary=str(notes.get("summary", "")),
        npcs=_strings(notes.get("npcs")),
        places=_strings(notes.get("places")),
        hooks=_strings(notes.get("hooks")),
        secrets=_strings(notes.get("secrets")),
        read_aloud=str(notes.get("read_aloud", "")),
        next_title=following.title if following else "",
        next_hooks=_strings(_notes(following).get("hooks")) if following else (),
        turns_off_plot=link.turns_off_plot,
        steer_gently=PULLS[adventure_pull(session, campaign_id)][0],
        steer_strongly=PULLS[adventure_pull(session, campaign_id)][1],
        notes_ready=current.status == "ready",
        section_titles=tuple(section.title for section in sections),
    )


# How many turns off the plot before the GM brings a hook, then brings the plot to the hero.
PULLS: dict[str, tuple[int, int]] = {"loose": (14, 28), "normal": (8, 16), "firm": (4, 8)}


def adventure_pull(session: Session, campaign_id: int) -> str:
    payload = session.exec(
        select(GameEvent.payload_json)
        .where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == "adventure_pull")
        .order_by(GameEvent.id.desc())  # type: ignore[union-attr]
    ).first()
    pull = str(json.loads(payload).get("pull", "normal")) if payload else "normal"
    return pull if pull in PULLS else "normal"


def set_adventure_pull(session: Session, campaign_id: int, pull: str) -> str:
    from dndllm26.game.campaigns import add_event

    if session.get(CampaignAdventure, campaign_id) is None:
        raise NotFoundError("This campaign is not playing an adventure.")
    if pull not in PULLS:
        raise ValueError(f"Unknown plot pull: {pull}")
    add_event(session, campaign_id, "adventure_pull", {"pull": pull})
    session.commit()
    return pull


def adventure_detail(session: Session, campaign_id: int) -> dict[str, Any] | None:
    """What the player may see: the book, how far along they are and the pull, never the chapters."""
    link = session.get(CampaignAdventure, campaign_id)
    if link is None:
        return None
    pull = adventure_pull(session, campaign_id)
    if story := story_of(link.document_id):
        here = min(max(link.current_position, 0), len(story.parts) - 1)
        return {
            "book": story.title, "pull": pull, "story": story.number, "part": here + 1,
            "parts": len(story.parts), "finished": here == len(story.parts) - 1,
            "onward": _story_snapshot(session, campaign_id, link, story).doorstep if here else "",
        }  # fmt: skip
    document = session.get(LoreDocument, link.document_id)
    return {
        "book": PurePath(document.filename).stem if document else "Adventure",
        "pull": pull,
    }


# --- The ready-made adventures --------------------------------------------------------------------

NOT_MET = -1  # turns off the plot, for an adventure the hero hasn't come across yet
FINISHED = "story_finished"


def shelf(session: Session) -> list[dict[str, Any]]:
    """Every ready-made adventure, with nothing in it that would spoil one."""
    told = {
        json.loads(payload or "{}").get("story")
        for payload in session.exec(
            select(GameEvent.payload_json).where(GameEvent.event_type == FINISHED)
        ).all()
    }
    return [
        {
            "number": story.number, "title": story.title, "tone": story.tone,
            "setting": story.setting, "kind": story.kind, "level": story.level,
            "blurb": story.blurb, "parts": len(story.parts), "finished": story.number in told,
            "moods": moods_of(story.number),
        }
        for story in STORIES
    ]  # fmt: skip


def _story_quest(session: Session, campaign_id: int, story: Story) -> Quest | None:
    return session.exec(
        select(Quest)
        .where(Quest.campaign_id == campaign_id, Quest.title == story.title)
        .where(Quest.status == "active")
    ).first()


def is_story_quest(session: Session, campaign_id: int, title: str) -> bool:
    """The adventure's own entry in the quest log, which only its last part closes."""
    link = session.get(CampaignAdventure, campaign_id)
    story = story_of(link.document_id) if link else None
    return story is not None and title == story.title


def _aim(session: Session, campaign_id: int, goal: str) -> None:
    from dndllm26.game.campaigns import get_or_create_world_state

    state = get_or_create_world_state(session, campaign_id)
    state.active_objective = goal
    session.add(state)


def begin_story(session: Session, campaign_id: int, story: Story, *, met: bool) -> None:
    """Put a campaign at the start of a story: its place in the book, and its quest."""
    link = session.get(CampaignAdventure, campaign_id) or CampaignAdventure(
        campaign_id=campaign_id, document_id=0
    )
    link.document_id, link.current_position = -story.number, 0
    link.turns_off_plot = 0 if met else NOT_MET
    link.updated_at = now_utc()
    goal = story.parts[0].goal
    session.add(link)
    session.add(
        Quest(campaign_id=campaign_id, title=story.title, objective=goal, milestone_reward=0)
    )
    if met:
        _aim(session, campaign_id, goal)
        if scene := FIRST.get(story.number):  # the scarecrows stand there in the evening
            from dndllm26.game.campaigns import add_event

            add_event(session, campaign_id, "clock", {"day": 1, "time": scene.time})


def take_up_story(session: Session, campaign_id: int, number: int) -> Story:
    """Bring a ready-made adventure into a campaign that's already being played."""
    from dndllm26.game.campaigns import add_event
    from dndllm26.game.lifecycle import playable_campaign

    playable_campaign(session, campaign_id)
    story = BY_NUMBER.get(number)
    if story is None:
        raise NotFoundError("There's no such adventure on the shelf.")
    link = session.get(CampaignAdventure, campaign_id)
    if link is not None and link.document_id == -number:
        raise ConflictError("You're already playing that adventure.")
    if link is not None and (old := story_of(link.document_id)):
        if quest := _story_quest(session, campaign_id, old):
            quest.status, quest.updated_at = "failed", now_utc()
            session.add(quest)
    begin_story(session, campaign_id, story, met=False)
    add_event(session, campaign_id, "story_taken_up", {"story": number, "title": story.title})
    session.add(
        Turn(campaign_id=campaign_id, speaker="System",
             content=f"A new adventure is on its way: {story.title}.")
    )  # fmt: skip
    session.commit()
    return story


def story_part_reached(session: Session, campaign_id: int, story: Story, position: int) -> None:
    """The quest log follows the story; its last part closes the book."""
    from dndllm26.game.campaigns import add_event
    from dndllm26.game.progression import finish_quest

    part = story.parts[position]
    quest = _story_quest(session, campaign_id, story)
    _aim(session, campaign_id, part.goal)
    if quest is not None:
        quest.objective, quest.updated_at = part.goal, now_utc()
        session.add(quest)
    if position < len(story.parts) - 1:
        return
    add_event(session, campaign_id, FINISHED, {"story": story.number, "title": story.title})
    campaign = session.get(Campaign, campaign_id)
    if quest is not None and campaign is not None:
        session.flush()
        finish_quest(session, campaign, quest)
    session.add(
        Turn(campaign_id=campaign_id, speaker="System", content=f"{story.title} has been told. "
             "Stay as long as you like; another adventure can begin whenever you're ready.")
    )  # fmt: skip


def next_position(story: Story, here: int, wanted: int) -> int:
    """Where the GM's bookmark may go. A small model can name a part far ahead by mistake, so a
    story moves at most two parts on, and to its aftermath only from the part before."""
    last = len(story.parts) - 1
    if wanted == last and here < last - 1:
        return here
    return wanted if wanted <= here + 2 else here


def move_story_on(session: Session, campaign_id: int) -> dict[str, Any]:
    """The player says the story has moved on and the GM hasn't noticed."""
    from dndllm26.game.combat import active_encounter
    from dndllm26.game.play import reach_part

    link = session.get(CampaignAdventure, campaign_id)
    story = story_of(link.document_id) if link else None
    if link is None or story is None:
        raise NotFoundError("This campaign isn't playing a ready-made adventure.")
    if active_encounter(session, campaign_id):
        raise ConflictError("Finish the fight first.")
    if link.current_position >= len(story.parts) - 1:
        raise ConflictError("This adventure has already been told.")
    reach_part(session, link, link.current_position + 1)
    at_the_doorstep(session, campaign_id)
    session.commit()
    return adventure_detail(session, campaign_id) or {}
