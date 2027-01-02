"""“Read the logbook”, says the player, and a storyteller makes a logbook up. In our own adventures it has been written already: whoever reads it, or
searches well where it lies, sees its own words, and the scene goes on from there."""

from __future__ import annotations

from collections.abc import Sequence
import json
import re

from sqlmodel import Session, col, select

from dndllm26.db.models import CampaignAdventure, Turn, WorldState
from dndllm26.game.papers import written_in
from dndllm26.game.stories import story_of
from dndllm26.game.stories.handouts import Handout, handouts_of, key_of
from dndllm26.game.types import CampaignContext

_READS = re.compile(
    r"\b(?:re-?read|reads?|look(?:s|ing)? (?:at|over|through|into)|stud(?:y|ies)|examines?|inspects?|check|unfolds?|opens?|takes? (?:out|the|his|her|a look)|picks? up|ask(?:s)? (?:\w+ )?(?:to see|for)|"
    r"(?:go|leaf|flick|page|thumb) (?:over|through)|what does|make out|decipher)\b",
    re.I,
)
_SPOILS = re.compile(r"\b(?:burns?|tears?|rips?|throws?|writes?|writing a|destroys?|eats?|sells?)\b", re.I)  # fmt: skip
_HUNTS = re.compile(r"\b(?:search(?:es)?|look(?:s)? (?:around|for)|rummages?|ransacks?|investigates?|go through|anything in writing|see what)\b", re.I)  # fmt: skip
FIRST_OPEN = 100  # the open stories' numbers begin here
LOOK_FOR_IT = "Look for anything in writing here."


def _in(pattern: str, where: str) -> bool:
    return bool(re.search(rf"\b(?:{pattern})\b", where, re.I))


def unread(
    session: Session, campaign_id: int, story: int, part: int, scenes: Sequence[str] | None = None
) -> tuple[Handout, ...]:
    """What this chapter has on paper that the hero hasn't read."""
    here = handouts_of(story, part)
    if not here:
        return ()
    told = scenes if scenes is not None else session.exec(
        select(Turn.content).where(Turn.campaign_id == campaign_id, Turn.speaker == "DM").order_by(col(Turn.id).desc()).limit(400)
    ).all()  # fmt: skip
    had = {key_of(one.text) for scene in told for one in written_in(scene)}
    return tuple(one for one in here if key_of(one.text) not in had)


def _here(context: CampaignContext) -> tuple[Handout, ...]:
    """What the chapter has on paper, or the open story."""
    return context.adventure.papers if context.adventure else context.world.on_paper


def of_an_open_story(session: Session, campaign_id: int) -> tuple[Handout, ...]:
    """One of the ten that begin at once: they have no chapters, and their letters lie about from the start."""
    from dndllm26.game.behind import story_behind
    from dndllm26.game.stories.open_stories import OPEN

    story = story_behind(session, campaign_id)
    if story not in OPEN:
        return ()
    return unread(session, campaign_id, FIRST_OPEN + OPEN.index(story), 0)


def now_read(context: CampaignContext, action: str, hero: str, lately: Sequence[str]) -> str:
    """The words themselves, when this move has them read; else ''."""
    papers = _here(context)
    if not papers or context.world.delve or _SPOILS.search(action):
        return ""
    scenes = " ".join(lately)
    # Only where the hero is now. A scrap beside a dead centipede was the poster from the inn they had left three scenes ago.
    around = f"{action} {context.world.current_location} {next(iter(lately), '')}"
    for one in papers:
        whole = _plain_title(one.title) in _plain_title(action)
        if _READS.search(action) and _in(one.named, action) and (whole or _in(one.named, scenes) and _in(one.where, around)):  # fmt: skip
            return one.words(hero)
    if _HUNTS.search(action):
        near = f"{action} {context.world.current_location} {next(iter(lately), '')}"
        for one in papers:
            if _in(one.where, near):
                return one.words(hero)
    return ""


def only_reads(context: CampaignContext, action: str) -> bool:
    """There's nothing to roll for in reading what lies there. Finding it is another matter."""
    from dndllm26.game.prompts import last_scenes

    return not _HUNTS.search(action) and bool(now_read(context, action, "", last_scenes(context, 4)))  # fmt: skip


def _plain_title(text: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", text.casefold().removeprefix("the ")))


def shown_whole(words: str) -> str:
    return (
        f"\n\nThe player has just read this, word for word:\n{words}\nIt has been shown whole: don't quote it, don't sum it up and don't tell what's in it again. Go on right after it: what the "
        "hero notices about the thing itself or about the place, who has seen them reading it, or what happens now."
    )


def in_its_own_words(
    told: str, context: CampaignContext, hero: str, lately: Sequence[str] = ()
) -> str:
    """The storyteller has quoted a letter of ours as they thought it might go. It says what it says."""
    papers = _here(context)
    if not papers or context.world.delve:
        return told
    around = f"{context.world.current_location} {told} {next(iter(lately), '')}"
    for paper in written_in(told):
        before = told[max(0, told.index(paper.raw) - 160) : told.index(paper.raw)]
        for one in papers:
            if _in(one.named, before) and _in(one.where, around):
                signed = f" —{one.signed}" if one.signed else ""
                return told.replace(
                    paper.raw, one.text.replace("{hero}", hero or "traveler") + signed, 1
                )
    return told


def guide_line(papers: Sequence[Handout]) -> str:
    """For the storyteller."""
    if not papers:
        return ""
    return (
        "In writing, somewhere in this part of the story: " + "; ".join(one.title for one in papers)
        + ". Let it be seen in passing where it belongs. What it says has been written already, and the player is shown it as soon as the hero reads it: so never quote it, make it up or "
        "sum it up yourself."
    )  # fmt: skip


def worth_reading(session: Session, campaign_id: int) -> None:
    """After a scene: when a letter lies there, or might, one of the ideas is to read it. No commit."""
    link = session.get(CampaignAdventure, campaign_id)
    story = story_of(link.document_id) if link else None
    state = session.exec(select(WorldState).where(WorldState.campaign_id == campaign_id)).first()
    if state is None:
        return
    session.flush()
    if link is not None and story is not None:
        left = unread(session, campaign_id, story.number, min(link.current_position, len(story.parts) - 1))  # fmt: skip
    else:
        left = of_an_open_story(session, campaign_id)
    if not left:
        return
    scene = session.exec(
        select(Turn.content).where(Turn.campaign_id == campaign_id, Turn.speaker == "DM").order_by(col(Turn.id).desc())
    ).first() or ""  # fmt: skip
    around = f"{state.current_location} {scene}"
    idea = next((_idea(one) for one in left if _in(one.named, scene) and _in(one.where, around)), "")  # fmt: skip
    if not idea and any(_in(one.where, state.current_location or "") for one in left):
        idea = LOOK_FOR_IT
    ideas = json.loads(state.choices_json or "[]")
    if not idea or idea in ideas:
        return
    from dndllm26.game.stories.doorsteps import DOORSTEPS

    step = DOORSTEPS.get((story.number, link.current_position), "") if story and link else ""
    first = ideas[:1] if ideas and ideas[0] == step else []
    state.choices_json = json.dumps([*first, idea, *ideas[len(first) :]][:3], ensure_ascii=False)
    session.add(state)


def _idea(one: Handout) -> str:
    title = one.title
    if title.split()[0] in {"The", "A", "An", "One"}:
        title = title[0].lower() + title[1:]
    return f"Read {title}."
