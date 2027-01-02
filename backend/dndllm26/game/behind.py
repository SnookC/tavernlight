"""What's really going on in one of the ten open stories, and what happens next in them if nobody does anything about it. A storyteller who
makes it up from scene to scene never gets to the bottom of a locked room, because there is none."""

from __future__ import annotations

import re

from sqlmodel import Session, col, select

from dndllm26.db.models import Campaign, CampaignAdventure, Quest, Turn, WorldState
from dndllm26.game.spine import spine_of
from dndllm26.game.stories.open_stories import OpenStory, open_story

EVERY = 8  # scenes from one thing that happens by itself to the next
STORY = 45  # scenes after which other work is talked of again


def story_behind(session: Session, campaign_id: int) -> OpenStory | None:
    campaign = session.get(Campaign, campaign_id)
    if campaign is None or session.get(CampaignAdventure, campaign_id) is not None:
        return None
    return open_story(campaign.setting or "") or spine_of(session, campaign_id)


def ask_the_question(session: Session, campaign_id: int) -> None:
    """Into the quest log with it, and into the storyteller's notes with the way to the answer. No commit."""
    from dndllm26.game.campaigns import add_event
    from dndllm26.game.mysteries import TRUTH

    story = story_behind(session, campaign_id)
    if story is None or _quest(session, campaign_id, story) is not None:
        return
    it = story.riddle
    session.add(
        Quest(campaign_id=campaign_id, title=it.quest, objective=story.goal, milestone_reward=2)
    )
    add_event(session, campaign_id, TRUTH, {
        "title": it.quest, "who": it.who, "what": it.what, "truth": story.truth, "clues": list(it.clues), "where": it.where, "done": story.ends,
    })  # fmt: skip


def _quest(session: Session, campaign_id: int, story: OpenStory) -> Quest | None:
    return session.exec(
        select(Quest).where(Quest.campaign_id == campaign_id, Quest.title == story.riddle.quest)
    ).first()


def _told(session: Session, campaign_id: int) -> list[str]:
    return list(
        session.exec(
            select(Turn.content)
            .where(Turn.campaign_id == campaign_id, Turn.speaker == "DM")
            .order_by(col(Turn.id))
        ).all()
    )


def under_way(session: Session, campaign_id: int) -> bool:
    story = story_behind(session, campaign_id)
    if story is None or _is_over(session, campaign_id, story):
        return False
    return len(_told(session, campaign_id)) < STORY


def _is_over(session: Session, campaign_id: int, story: OpenStory) -> bool:
    quest = _quest(session, campaign_id, story)
    return quest is not None and quest.status != "active"


_TALKS = re.compile(r"; talks like this: “(?P<line>.+)”$")


def _plain(text: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", text.casefold().replace("’", "").replace("'", "")))


def _person(line: str, told: str) -> str:
    """With how they talk, until they've said it."""
    found = _TALKS.search(line)
    if found and " ".join(_plain(found["line"]).split()[:6]) in told:
        return line[: found.start()]
    return line


# A note behind a candle told the whole of it in the third scene: “Tamsin opened the doors herself.” Nobody lets slip what they don't know.
NOT_YET = (
    "There's an answer to all this, and it has been written down; you get it as soon as the hero is close to it. Until then nobody and nothing in the story explains it: no note, no confession, "
    "no clever servant. Let the hero see what's strange, meet these people and learn what each of them wants, and wonder."
)
LONG_ENOUGH = 24


def _near_the_answer(session: Session, campaign_id: int, story: OpenStory, scenes: list[str]) -> bool:  # fmt: skip
    """Two clues of three, or face to face with whoever it was, or at the very place."""
    from dndllm26.game.mysteries import mysteries
    from dndllm26.game.places import at_the_spot

    known = mysteries(session, campaign_id).get(story.riddle.quest)
    if len(scenes) >= LONG_ENOUGH or known is not None and len(known.found) >= 2:
        return True
    first = re.escape(_A_TITLE.sub("", story.riddle.who).split()[0])
    state = session.exec(select(WorldState).where(WorldState.campaign_id == campaign_id)).first()
    here = state.npcs_json if state else ""
    # Whoever was there from the first scene on is a suspect like the others.
    met = bool(re.search(rf"\b{first}\b", here)) and not re.search(rf"\b{first}\b", scenes[0] if scenes else "")  # fmt: skip
    return met or at_the_spot(story.riddle.where, state.current_location if state else "")


_A_TITLE = re.compile(r"^(?:the|old|mistress|mister|miss|lady|lord|sir|captain|reeve|doctor|father|mother|sister|brother|saint) (?=\w)", re.I)  # fmt: skip


def _as_they_seem(line: str, who: str) -> str:
    """Whoever is behind it is one of several, as long as nobody knows better."""
    name, dash, rest = line.partition(" - ")
    if not dash or not (set(_plain(_A_TITLE.sub("", who)).split()[:1]) & set(_plain(name).split())):
        return line
    what, talks, how = rest.partition("; talks like this:")
    seems = re.split(r",| who | and ", what)[0]
    return f"{name}{dash}{seems}, and has something they'd rather not speak of{talks}{how}"


def behind(session: Session, campaign_id: int) -> str:
    """For the GM, in every scene of an open story."""
    story = story_behind(session, campaign_id)
    if story is None or _is_over(session, campaign_id, story):
        return ""
    scenes = _told(session, campaign_id)
    steps, now = divmod(len(scenes), EVERY)
    happened, left = story.happens[: max(0, steps - (now == 0))], story.happens[max(0, steps - (now == 0)) :]  # fmt: skip
    due = left[0] if left and steps and now == 0 else ""
    told = _plain("\n".join(scenes[-120:]))
    near = _near_the_answer(session, campaign_id, story, scenes)
    people = "\n".join(
        f"- {_person(one if near else _as_they_seem(one, story.riddle.who), told)}" for one in story.people
    )  # fmt: skip
    lines = [
        "The story behind it all (GM only: the hero finds it out by what they do, piece by piece, and you never tell it to them):",
        story.truth if near else NOT_YET,
        f"People in it. Nobody talks like anybody else; a line given here may be said once, and after that other things in the same manner:\n{people}",
        "Places in it: " + "; ".join(story.places),
    ]
    if happened:
        lines.append("This has happened already: " + " ".join(happened))
    if due:
        lines.append(
            f"And in this very scene, whatever the hero is doing, this happens too, and they see it or hear of it: {due}"
        )
    elif left:
        lines.append(f"This will happen later if nobody prevents it; don't tell it yet: {left[0]}")
    from dndllm26.game.on_paper import guide_line, of_an_open_story

    if papers := guide_line(of_an_open_story(session, campaign_id)):
        lines.append(papers)
    lines.append(f"The story is over when {story.ends}. Until then it goes on, and every scene has to do with it.")  # fmt: skip
    return "\n".join(lines)


def not_to_be_told(behind: str) -> list[str]:
    """The lines of it that the hero has to find out."""
    lines = behind.split("\n")
    return [*lines[1:2], *(one.partition(": ")[2] for one in lines if one.startswith("This will happen later"))]  # fmt: skip
