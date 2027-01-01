"""The end of the tale: when the player says it's over, the GM tells what became of everybody.

The chronicle, the finished quests, the people who mattered and how they feel, what the hero owns: all of it goes in,
and one last page comes out. It's written into the story like any scene. Nobody is stopped from playing on."""

from __future__ import annotations

import json
import re
from typing import TYPE_CHECKING

from sqlmodel import Session, col, select

from dndllm26.core.errors import ConflictError, ModelResponseError
from dndllm26.db.models import (
    Campaign,
    Character,
    FallenHero,
    GameEvent,
    NpcMemory,
    Quest,
    Turn,
    WorldState,
)

if TYPE_CHECKING:
    from dndllm26.llm.client import ModelService

ENDED = "tale_ended"
HEADING = "Epilogue"
MOST = 6000  # letters
LEAST_MOVES = 8  # a tale has to have been told before it can end
EPILOGUE_SYSTEM = (
    "You write the last page of a tabletop campaign for the player who lived it: warm, exact and unhurried, in plain "
    "words. Output only the page itself, in prose, without a heading."
)


def _facts(session: Session, campaign: Campaign) -> str:
    from dndllm26.game.bonds import settled
    from dndllm26.game.chronicle import chronicle_entries
    from dndllm26.game.deeds import renown
    from dndllm26.game.fortunes import fortune
    from dndllm26.game.holdings import owned
    from dndllm26.game.crime import trade
    from dndllm26.game.hunts import run as hunts
    from dndllm26.game.journeys import travel
    from dndllm26.game.realm import rule as realm
    from dndllm26.game.ships import voyage
    from dndllm26.game.worlds import visit as worlds
    from dndllm26.game.spirits import PURPOSES, current

    cid = campaign.id or 0
    party = session.exec(
        select(Character).where(Character.campaign_id == cid).order_by(col(Character.id))
    ).all()
    hero = next((one for one in party if one.role == "protagonist"), None)
    friends = [one for one in party if one.role != "protagonist"]
    quests = session.exec(
        select(Quest).where(Quest.campaign_id == cid).order_by(col(Quest.id))
    ).all()
    done = [one.title for one in quests if one.status == "complete"][-10:]
    left = [one.title for one in quests if one.status == "active"][-5:]
    people = session.exec(
        select(NpcMemory).where(NpcMemory.campaign_id == cid).order_by(col(NpcMemory.id).desc())
    ).all()
    # The ones who feel something about the hero, before those who merely met them.
    warm = {"loyal": 0, "hostile": 1, "friendly": 2, "wary": 3}
    who = sorted(people, key=lambda one: warm.get(one.attitude, 9))[:8]
    dead = session.exec(select(FallenHero).where(FallenHero.campaign_id == cid)).all()
    state = session.exec(select(WorldState).where(WorldState.campaign_id == cid)).first()
    entries = chronicle_entries(session, cid)
    scenes = session.exec(
        select(Turn.content).where(Turn.campaign_id == cid, Turn.speaker == "DM")
        .order_by(col(Turn.id).desc()).limit(3)
    ).all()  # fmt: skip
    together = settled(session, cid)
    blade = current(session, cid)
    houses = [one.title for one, _trouble in owned(session, cid)][:8]
    rows = [
        f"The campaign: {campaign.title}. {campaign.setting} Tone: {campaign.tone}.",
        f"The hero: {hero.name}, {hero.ancestry} {hero.character_class}, level {hero.level}. {hero.backstory[:500]}"
        if hero else "",
        f"Known for: {renown(session, cid)}" if renown(session, cid) else "",
        f"With them at the end: {'; '.join(f'{one.name}, {one.ancestry} {one.character_class}' for one in friends)}"
        if friends else "With them at the end: nobody.",
        f"Those who died on the way: {'; '.join(one.name for one in dead)}" if dead else "",
        f"What they own: about {fortune(session, cid):,} gp in all{', and ' + ', '.join(houses) if houses else ''}."
        if hero else "",
        f"What they finished: {'; '.join(done)}" if done else "",
        voyage.told_of(session, cid),
        travel.told_of(session, cid),
        hunts.told_of(session, cid),
        realm.told_of(session, cid),
        worlds.told_of(session, cid),
        trade.told_of(session, cid),
        f"What was left undone: {'; '.join(left)}" if left else "",
        f"Settled together, for good: {' '.join(together)}" if together else "",
        f"In the hero's hand: {blade.name}, a {blade.weapon} with a mind of its own, that {PURPOSES[blade.purpose].wants}."
        if blade else "",
        "People: " + "; ".join(
            f"{one.name} ({one.attitude}{': ' + str(notes[-1]) if (notes := json.loads(one.notes_json or '[]')) else ''})"
            for one in who
        ) if who else "",
        "The story so far:\n" + "\n".join(f"- {one}" for one in entries[-12:]) if entries else "",
        f"Where it ends: {state.current_location}. {state.scene_summary}" if state else "",
        "The last scenes:\n" + "\n".join(" ".join(one.split())[:700] for one in reversed(scenes)),
    ]  # fmt: skip
    return "\n".join(row for row in rows if row)


def epilogue_prompt(session: Session, campaign: Campaign, wish: str = "") -> str:
    wanted = (
        f"The player would like this for their hero: {wish.strip()[:300]}\n" if wish.strip() else ""
    )
    gone = _the_last_of_them(session, campaign.id or 0)
    if gone:
        return f"""{_facts(session, campaign)}

{gone}
{wanted}Write the epilogue of this tale, 200 to 320 words. The hero is dead, and stays dead: speak to them as "you", the way
people speak to somebody at a graveside. First how it's told now, in the place where it happened. Then the years after: what
each companion and two or three of the people above did with them, by name, each with one small, definite thing (a letter
that came too late, a chair that stays empty, a tune that somebody still whistles). What was left undone is still out there.
End on one quiet picture, not on a moral. Nothing here may contradict what is written above."""
    return f"""{_facts(session, campaign)}

{wanted}Write the epilogue of this tale, 220 to 340 words, to the player as "you". First the last evening of it, where they
are now. Then the years after: what became of the hero, of each companion, and of two or three of the people above,
by name, each with one small, definite thing (a letter, a shop sign, a grave with fresh flowers). What was left undone
is still out there, or somebody else takes it up. What they own and what they did has consequences. End on one quiet
picture, not on a moral. Nothing here may contradict what is written above, and nobody who died is alive."""


def _the_last_of_them(session: Session, campaign_id: int) -> str:
    """How the hero died, when nobody has taken their place."""
    from dndllm26.game.history import fallen_heroes, needs_successor

    if not needs_successor(session, campaign_id):
        return ""
    last = [one for one in fallen_heroes(session, campaign_id) if one.role == "protagonist"][-1:]
    return "".join(f"The hero, {one.name}, died in {one.place}: {one.cause}" for one in last)


def ended(session: Session, campaign_id: int) -> bool:
    return (
        session.exec(
            select(GameEvent.id).where(
                GameEvent.campaign_id == campaign_id, GameEvent.event_type == ENDED
            )
        ).first()
        is not None
    )


def ready_to_end(session: Session, campaign_id: int) -> bool:
    from dndllm26.game import one_life

    if one_life.over(session, campaign_id):
        return True
    moves = session.exec(
        select(Turn.id).where(Turn.campaign_id == campaign_id, Turn.speaker == "Player")
    ).all()
    return len(moves) >= LEAST_MOVES


async def write_epilogue(
    session: Session, models: ModelService, campaign_id: int, wish: str = ""
) -> str:
    """The last page, written into the story. No undoing it, and nothing to stop the next move."""
    from dndllm26.game.campaigns import add_event
    from dndllm26.game.combat import active_encounter
    from dndllm26.game.progression import _require_idle

    campaign = session.get(Campaign, campaign_id)
    if campaign is None:
        raise ConflictError("There is no such campaign.")
    if active_encounter(session, campaign_id):
        raise ConflictError("Finish the fight first. It may be the end by itself.")
    _require_idle(session, campaign_id)
    if not ready_to_end(session, campaign_id):
        raise ConflictError("This tale has only just begun. Play a little more of it first.")
    text = await models.chat_text(
        EPILOGUE_SYSTEM, epilogue_prompt(session, campaign, wish),
        model=models.chat_model or None, temperature=0.7, num_predict=900,
    )  # fmt: skip
    page = "\n\n".join(" ".join(part.split()) for part in text.split("\n\n") if part.strip())
    page = re.sub(r"^\W*epilogue\b\W*(?=\w|[\"“])", "", page, flags=re.I).strip()
    if len(page) < 120:
        raise ModelResponseError("The last page came out empty. Try again.")
    if len(page) > MOST:
        page = f"{page[:MOST].rsplit('. ', 1)[0].rstrip('.')}."
    session.add(Turn(campaign_id=campaign_id, speaker="DM", content=f"{HEADING}\n\n{page}"))
    add_event(session, campaign_id, ENDED, {"wish": wish.strip()[:300]})
    session.commit()
    return page
