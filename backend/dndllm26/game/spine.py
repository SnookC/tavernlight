"""Whoever writes a setting of their own gets a storyteller who doesn't know either what's going on. So, while the player reads the first
scene, it's asked: who wants what, what happens next if nobody stops it, and where the answer lies. It never tells the player that it has."""

from __future__ import annotations

import json
import logging
import random
import re
from typing import Literal

from pydantic import BaseModel, ConfigDict
from sqlalchemy.engine import Engine
from sqlmodel import Session, col, select

from dndllm26.core.errors import AppError
from dndllm26.db.models import (
    Campaign,
    CampaignAdventure,
    CampaignLore,
    Character,
    GameEvent,
    Turn,
    WorldState,
)
from dndllm26.game.stories.first_scenes import FirstScene
from dndllm26.game.stories.open_stories import OpenStory, Riddle, open_story
from dndllm26.llm.client import ModelService

logger = logging.getLogger(__name__)
SPINE, GAVE_UP = "story_spine", "story_spine_failed"
TRIES = 2
LATEST = 3  # scenes: whoever is in the middle of a story has one already


class Someone(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    is_a: Literal["man", "woman"] = "man"
    who: str
    says: str


class SpineOutput(BaseModel):
    """What's going on in a story of the player's own, who is in it, and what happens by itself."""

    model_config = ConfigDict(extra="forbid")

    truth: str
    people: list[Someone]
    places: list[str]
    happens: list[str]
    ends: str
    question: str
    behind_it: str
    clues: list[str]
    where: str
    goal: str


def spine_of(session: Session, campaign_id: int) -> OpenStory | None:
    row = session.exec(
        select(GameEvent.payload_json)
        .where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == SPINE)
        .order_by(col(GameEvent.id).desc())
    ).first()
    if not row:
        return None
    one = json.loads(row)
    return OpenStory(
        one["title"], "", one["goal"],
        Riddle(one["title"], one["who"], one["what"], one["where"], tuple(one["clues"])),
        FirstScene("", "", "", ("", "", ""), ()),
        one["truth"], tuple(one["people"]), tuple(one["places"]), tuple(one["happens"]), one["ends"],
    )  # fmt: skip


def needs_one(session: Session, campaign_id: int) -> bool:
    """A story of the player's own, at its very beginning, that isn't from a book and isn't one of ours."""
    campaign = session.get(Campaign, campaign_id)
    if campaign is None or session.get(CampaignAdventure, campaign_id) is not None:
        return False
    if open_story(campaign.setting or "") is not None or len((campaign.setting or "").split()) < 4:
        return False
    if session.exec(select(CampaignLore.campaign_id).where(CampaignLore.campaign_id == campaign_id)).first():  # fmt: skip
        return False  # the player has given it books to go by
    made = session.exec(
        select(GameEvent.event_type).where(
            GameEvent.campaign_id == campaign_id, col(GameEvent.event_type).in_((SPINE, GAVE_UP))
        )
    ).all()
    if SPINE in made or made.count(GAVE_UP) >= TRIES:
        return False
    told = session.exec(
        select(Turn.id).where(Turn.campaign_id == campaign_id, Turn.speaker == "DM")
    ).all()
    return 1 <= len(told) <= LATEST


def _names(session: Session, campaign_id: int) -> list[str]:
    from dndllm26.game.fresh_names import POOLS

    chance = random.Random(f"spine:{campaign_id}")
    return [*chance.sample(POOLS["woman"], 2), *chance.sample(POOLS["man"], 2)]


def _asked(session: Session, campaign: Campaign) -> tuple[str, str]:
    cid = campaign.id or 0
    opening = session.exec(
        select(Turn.content).where(Turn.campaign_id == cid, Turn.speaker == "DM").order_by(col(Turn.id))
    ).first()  # fmt: skip
    state = session.exec(select(WorldState).where(WorldState.campaign_id == cid)).first()
    hero = session.exec(select(Character).where(Character.campaign_id == cid, Character.role == "protagonist")).first()  # fmt: skip
    met = ", ".join(one.partition(",")[0] for one in json.loads(state.npcs_json or "[]")) if state else ""  # fmt: skip
    system = (
        "You plan short adventures for a tabletop Game Master. Return only data matching the supplied JSON schema. Write the JSON on one line, with no line breaks or indentation. "
        "Inside it, write whole, plain sentences."
    )
    user = f"""
The game: {campaign.title}. {campaign.setting} Tone: {campaign.tone}.
It has begun with this scene:
{" ".join((opening or "").split())[:1600]}
Met so far: {met or "nobody yet"}. The player's hero is {hero.name if hero else "a stranger"}: leave them out of it.

Work out what is really going on, so that the Game Master can play it for an evening. It fits the scene above, and explains what is strange in it.
truth: three sentences. Who did what, to whom, and why. The reason is a human one: money, love, shame, fear, envy or a promise. No prophecy, no ancient evil, no cult, no artifact.
people: four people. The first is whoever the hero has met in that scene. The others are new, and are called {", ".join(_names(session, cid))} or some of these. who: what they do and what they want, in ten to fifteen words. says: one sentence that only this person would say, with something odd or particular in it.
places: four places near here, three to eight words each, each with one thing that's only there.
happens: five sentences, one after the other. Each is something that happens by itself, in the next days, because of the truth, if nobody stops it; somebody can see or hear it. The last is the worst.
ends: when the story is over, as a condition, such as "the ring is back on the widow's hand, or at the bottom of the lake".
question: two to four words for the quest log, such as "The Widow's Ring".
behind_it: the name of the one of these people who is behind it.
clues: three sentences, each a definite fact that can be found or told, with a place, a time or a thing in it. The first is easy to come by. Only the third points to the one who is behind it.
where: the place where they can be found.
goal: what the hero should find out or do first, as an order, under ten words. It gives nothing away.
""".strip()
    return system, user


def _tidy(text: str, most: int) -> str:
    return " ".join(text.replace('"', "").split()).strip(" ;,")[:most].strip()


def _whole(text: str, most: int) -> str:
    text = _tidy(text, most)
    return text if text[-1:] in ".!?" else f"{text}."


def _kept(answer: SpineOutput, hero: str) -> dict[str, object] | None:
    """What can be used of it, or None."""
    people = []
    for one in answer.people[:5]:
        name = _tidy(one.name, 60)
        if not re.match(r"^[A-Z]", name) or hero.split()[0].casefold() in name.casefold() or len(one.who.split()) < 4:  # fmt: skip
            continue
        line = _whole(one.says, 160).strip("“”'‘’")
        people.append(
            f"{name} (a {one.is_a}) - {_tidy(one.who, 160).rstrip('.')}; talks like this: “{line}”"
        )
    happens = [_whole(one, 220) for one in answer.happens if len(one.split()) >= 5][:5]
    clues = [_whole(one, 200) for one in answer.clues if len(one.split()) >= 4][:3]
    who = _tidy(answer.behind_it, 60).split(",")[0].split(" (")[0]
    called = re.findall(r"[A-Z][\w'’-]+", who)
    known = next((one for one in people if any(re.search(rf"\b{re.escape(part)}\b", one.partition(" (")[0]) for part in called)), "")  # fmt: skip
    if (
        len(people) < 3 or len(happens) < 4 or len(clues) < 3 or not known
        or len(answer.truth.split()) < 12 or len(answer.ends.split()) < 4 or not answer.question.strip()
    ):  # fmt: skip
        return None
    goal = _whole(answer.goal, 90)
    return {
        "title": _tidy(answer.question, 60).strip(".?!"), "goal": goal[:1].upper() + goal[1:], "truth": _whole(answer.truth, 700),
        "people": people, "places": [_tidy(one, 90).rstrip(".") for one in answer.places if one.strip()][:5], "happens": happens,
        "ends": _tidy(answer.ends, 200).rstrip("."), "who": known.partition(" (")[0], "what": _tidy(known.partition(" - ")[2].partition(";")[0], 120),
        "where": _tidy(answer.where, 120).rstrip("."), "clues": clues,
    }  # fmt: skip


async def work_it_out(engine: Engine, models: ModelService, campaign_id: int) -> bool:
    """After the first scene, while the player reads it. Whatever goes wrong, the game goes on without it."""
    from dndllm26.game.behind import ask_the_question
    from dndllm26.game.campaigns import add_event

    try:
        with Session(engine) as session:
            if not needs_one(session, campaign_id):
                return False
            campaign = session.get(Campaign, campaign_id)
            assert campaign is not None
            system, user = _asked(session, campaign)
            hero = session.exec(select(Character.name).where(Character.campaign_id == campaign_id, Character.role == "protagonist")).first()  # fmt: skip
        answer = await models.chat_structured(
            system, user, SpineOutput, model=models.utility_model, temperature=0.8, num_predict=1100
        )  # fmt: skip
        kept = _kept(answer, hero or "Nobody")
        with Session(engine) as session:
            add_event(session, campaign_id, SPINE if kept else GAVE_UP, kept or {})
            if kept:
                session.flush()
                ask_the_question(session, campaign_id)
            session.commit()
        return kept is not None
    except AppError as error:
        logger.info("No story worked out behind this one: %s", error)
    except Exception:
        logger.exception("Working out a story failed")
    return False


async def after_a_move(engine: Engine, models: ModelService, campaign_id: int) -> None:
    """What the storyteller thinks about while the player reads: the whole story first, and then its newest question."""
    from dndllm26.game.mysteries import work_out

    if await work_it_out(engine, models, campaign_id):
        return
    from dndllm26.game.post import think_of_the_hero

    if not await think_of_the_hero(engine, models, campaign_id):
        await work_out(engine, models, campaign_id)
