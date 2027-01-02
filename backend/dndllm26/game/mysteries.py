"""What is behind a quest. When the story opens one that has something to find out, the game works
out the truth in the background: who is behind it and why, three clues, where it can be settled.
The GM gets one clue at a time to play with, so a mystery has an answer from its first evening."""

from __future__ import annotations

import json
import logging
import random
import re
from collections.abc import Iterable
from typing import TYPE_CHECKING, Any

from sqlalchemy import Engine
from sqlmodel import Session, col, select

from dndllm26.core.errors import AppError
from dndllm26.db.models import Campaign, GameEvent, NpcMemory, Quest, Turn, WorldState
from dndllm26.game.schemas import QuestTruthOutput
from dndllm26.game.types import Mystery

if TYPE_CHECKING:
    from dndllm26.llm.client import ModelService

logger = logging.getLogger(__name__)
TRUTH, CLUE, GAVE_UP = "quest_truth", "clue_found", "quest_truth_failed"
TRIES = 3
_HIDDEN = re.compile(
    r"\b(?:investigat\w*|find out|discover|uncover|reveal|solve|unmask|identify|who|whose|why|"
    r"what (?:happened|became|is)|missing|vanish\w*|disappear\w*|kidnap\w*|abduct\w*|lost|ghost\w*|haunt\w*|"
    r"murder\w*|killed|killer|stolen|steal\w*|theft|thief|thieves|myster\w*|secrets?|strange|suspicious|"
    r"rumou?rs?|trace|track down|search for|look into|sabotage\w*|poison\w*|blackmail\w*|curse\w*|"
    r"conspir\w*|traitor|spy|smuggl\w*|rescue|find (?-i:[A-Z])\w+|find the \w+)\b", re.I,
)  # fmt: skip
_CONFRONTS = re.compile(
    r"\b(?:grab|catch|seize|unmask|confront|accuse|follow|chase|corner|trap|ambush|it was you|it's you|"
    r"i know (?:it|that|what|who|why)|you did it|the truth is|admit|confess)\b", re.I,
)  # fmt: skip


def _events(session: Session, campaign_id: int, kind: str) -> list[dict[str, Any]]:
    rows = session.exec(
        select(GameEvent.payload_json)
        .where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == kind)
        .order_by(col(GameEvent.id))
    ).all()
    return [json.loads(row) for row in rows]


def mysteries(session: Session, campaign_id: int) -> dict[str, Mystery]:
    """By quest title, whether the quest is still open or not."""
    found: dict[str, list[int]] = {}
    for one in _events(session, campaign_id, CLUE):
        found.setdefault(one["title"], []).append(int(one["clue"]))
    return {
        one["title"]: Mystery(
            one["title"], one["who"], one["what"], one["truth"], tuple(one["clues"]),
            tuple(sorted(set(found.get(one["title"], [])))), one["where"], one["done"],
        )
        for one in _events(session, campaign_id, TRUTH)
    }  # fmt: skip


def without_answer(session: Session, campaign_id: int) -> Quest | None:
    """The newest open quest that has something to find out and nobody knows what."""
    from dndllm26.game.adventure_store import is_story_quest
    from dndllm26.game.jobs import open_jobs

    from dndllm26.game.behind import under_way

    if under_way(session, campaign_id):
        return None  # it has a question and an answer of its own, and doesn't need a second culprit
    known = set(mysteries(session, campaign_id))
    tried = [one["title"] for one in _events(session, campaign_id, GAVE_UP)]
    jobs = {one["title"] for one in open_jobs(session, campaign_id)}
    for quest in session.exec(
        select(Quest)
        .where(Quest.campaign_id == campaign_id, Quest.status == "active")
        .order_by(col(Quest.id).desc())
    ).all():
        if quest.title in known | jobs or tried.count(quest.title) >= TRIES:
            continue
        if not _HIDDEN.search(f"{quest.title}. {quest.objective}"):
            continue
        if not is_story_quest(session, campaign_id, quest.title):
            return quest
    return None


def _prompt(session: Session, campaign: Campaign, quest: Quest, name: str) -> tuple[str, str]:
    cid = campaign.id or 0
    turns = session.exec(
        select(Turn)
        .where(Turn.campaign_id == cid, col(Turn.speaker).in_(["DM", "Player"]))
        .order_by(col(Turn.id).desc())
        .limit(7)
    ).all()
    scenes = "\n".join(
        f"{turn.speaker}: {' '.join(turn.content.split())[:700]}" for turn in reversed(turns)
    )
    people = session.exec(select(NpcMemory.name).where(NpcMemory.campaign_id == cid)).all()
    state = session.exec(select(WorldState).where(WorldState.campaign_id == cid)).first()
    system = (
        "You plan small mysteries for a tabletop Game Master. Return only data matching the supplied "
        "JSON schema. Write the JSON on one line, with no line breaks or indentation. Inside it, "
        "write whole, plain sentences."
    )
    user = f"""
The game: {campaign.setting} Tone: {campaign.tone}. The hero is at: {state.current_location if state else "a town"}.
The last scenes:
{scenes}
People the hero knows: {", ".join(people[-12:]) or "nobody yet"}
A new quest has come up: "{quest.title}". {quest.objective}

Work out what is really going on, so that the Game Master can play it. It must fit everything told above.
behind_it: what {name} is, such as "a wig maker" or "the merchant's sister". {name} is behind it, and
the hero hasn't met them.
truth: two sentences: what {name} did, and why. The reason is an ordinary human one: money, love, shame,
fear or a promise. No prophecy, no ancient evil, no artifact, no cult.
clues: three sentences, each a definite fact the hero can find or be told, with a name, a place, a time or
a thing in it. The first is easy to come by and doesn't name {name}. The second makes somebody else look
guilty or changes what it's about, and doesn't name {name} either. The third points straight to {name}.
where: the place near here where {name} can be found.
done: how it ends well, as a condition, such as "the ring is back on the widow's hand".
""".strip()
    return system, user


def _new_name(session: Session, campaign_id: int, quest: Quest) -> str:
    from dndllm26.game.jobs import MEN, WOMEN

    told = " ".join(
        [
            *session.exec(select(NpcMemory.name).where(NpcMemory.campaign_id == campaign_id)).all(),
            *(one["who"] for one in _events(session, campaign_id, TRUTH)),
            *(one["who"] for one in _events(session, campaign_id, "job_taken")),
        ]
    ).casefold()
    names = [one for one in WOMEN + MEN if one.casefold() not in told]
    return random.Random(f"{campaign_id}:{quest.title}").choice(names or list(WOMEN + MEN))


def _tidy(text: str, most: int) -> str:
    return " ".join(text.split()).strip(" ;,")[:most]


async def work_out(engine: Engine, models: ModelService, campaign_id: int) -> bool:
    """After a move, while the player reads: give the newest open question its answer. Whatever goes
    wrong, the game goes on without it."""
    from dndllm26.game.campaigns import add_event
    from dndllm26.game.play import _same_subject

    try:
        with Session(engine) as session:
            quest = without_answer(session, campaign_id)
            campaign = session.get(Campaign, campaign_id)
            if quest is None or campaign is None:
                return False
            title = quest.title
            twin = next(
                (one for one in mysteries(session, campaign_id).values()
                 if _same_subject(one.title, title)), None,
            )  # fmt: skip
            if twin is not None:  # a second quest about the same ghost has the same answer
                add_event(session, campaign_id, TRUTH, {
                    "title": title, "who": twin.who, "what": twin.what, "truth": twin.truth,
                    "clues": list(twin.clues), "where": twin.where, "done": twin.done,
                })  # fmt: skip
                for number in twin.found:
                    add_event(session, campaign_id, CLUE, {"title": title, "clue": number})
                session.commit()
                return True
            name = _new_name(session, campaign_id, quest)
            system, user = _prompt(session, campaign, quest, name)
        answer = await models.chat_structured(
            system, user, QuestTruthOutput, model=models.utility_model, temperature=0.7,
            num_predict=360,
        )  # fmt: skip
        clues = [_tidy(one, 200) for one in answer.clues if len(one.split()) >= 4][:3]
        with Session(engine) as session:
            if len(clues) < 3 or len(answer.truth.split()) < 6 or not answer.done.strip():
                add_event(session, campaign_id, GAVE_UP, {"title": title})
                session.commit()
                return False
            what = re.sub(rf"^{re.escape(name)}(?:,| is)?\s*", "", _tidy(answer.behind_it, 80))
            add_event(session, campaign_id, TRUTH, {
                "title": title, "who": name, "what": what, "truth": _tidy(answer.truth, 400),
                "clues": clues, "where": _tidy(answer.where, 120), "done": _tidy(answer.done, 160),
            })  # fmt: skip
            session.commit()
        return True
    except AppError as error:
        logger.info("No answer worked out for a quest this time: %s", error)
    except Exception:
        logger.exception("Working out a quest failed")
    return False


_PLAIN = frozenset(
    "about after again also been before being between could does doing down each from have hero hers "
    "herself himself into just know known knows like made make many more most must near never once only "
    "other over people person place same says seen since some somebody someone something still such "
    "than that their them then there these they thing this those time told took under very want was "
    "were what when where which while will with would your".split()
)


def _stems(text: str) -> set[str]:
    return {word[:6] for word in re.findall(r"[a-z]{4,}", text.casefold()) if word not in _PLAIN}


def _is_told(clue: str, told: set[str]) -> bool:
    words = _stems(clue)
    # Half of it isn't enough: that a blacksmith's apprentice knows something about the wheel doesn't tell who bought it.
    return len(words & told) >= max(3, -(-len(words) * 13 // 20))


_FINDS_OUT = frozenset(
    "investigation perception insight persuasion intimidation deception arcana history religion nature "
    "survival".split()
)


_LOOKS = re.compile(
    r"\b(?:search|look for|look (?:in|under|behind)|examin|inspect|spy|eavesdrop|listen|follow|watch)\w*",
    re.I,
)


def _closeness(one: Mystery, near: set[str]) -> int:
    return len(_stems(f"{one.title} {one.who} {one.where} {' '.join(one.clues)}") & near)


def note_clues(
    session: Session, campaign_id: int, dm_text: str, *, action: str = "", won: str = ""
) -> list[str]:
    """After a scene: the clues it gave. The player gets each in so many words. A check won (`won`
    is its skill) while looking into something always turns up the next one. No commit."""
    from dndllm26.game.campaigns import add_event

    told = _stems(dm_text)
    open_titles = set(_open(session, campaign_id))
    lines: list[str] = []
    for one in mysteries(session, campaign_id).values():
        if one.title not in open_titles:
            continue
        for number, clue in enumerate(one.clues):
            if number in one.found or not _is_told(clue, told):
                continue
            add_event(session, campaign_id, CLUE, {"title": one.title, "clue": number})
            line = f"Clue: {clue}"
            if line not in lines:  # two quests about one ghost share their clues
                lines.append(line)
                session.add(Turn(campaign_id=campaign_id, speaker="System", content=line))
            break  # one at a time: the next scene has room for the next
    if not lines and won and (won.casefold() in _FINDS_OUT or _LOOKS.search(action)):
        near = _stems(f"{action} {dm_text}")
        close = [
            (_closeness(one, near) + 2 * bool(_stems(one.title) & _stems(action)), one)
            for one in open_mysteries(session, campaign_id)
            if len(one.found) < len(one.clues)
        ]  # fmt: skip
        best = max(close, key=lambda pair: pair[0], default=(0, None))
        if best[1] is not None and best[0] >= 3:
            one = best[1]
            number = next(n for n in range(len(one.clues)) if n not in one.found)
            for other in mysteries(session, campaign_id).values():  # its twin knows it too
                if other.title in open_titles and one.clues[number] in other.clues:
                    twin = {"title": other.title, "clue": other.clues.index(one.clues[number])}
                    add_event(session, campaign_id, CLUE, twin)
            # It needn't have to do with this room: the hero has been listening all day.
            lines.append(f"It comes back to you. Clue: {one.clues[number]}")
            session.add(Turn(campaign_id=campaign_id, speaker="System", content=lines[0]))
    return lines


def _open(session: Session, campaign_id: int) -> list[str]:
    return list(
        session.exec(
            select(Quest.title).where(Quest.campaign_id == campaign_id, Quest.status == "active")
        ).all()
    )


def open_mysteries(session: Session, campaign_id: int) -> tuple[Mystery, ...]:
    """For the GM: what is behind the quests still open, the newest last, and one of a kind."""
    from dndllm26.game.play import _same_subject

    known = mysteries(session, campaign_id)
    kept: list[Mystery] = []
    for title in _open(session, campaign_id):
        one = known.get(title)
        if one and not any(_same_subject(one.title, other.title) for other in kept):
            kept.append(one)
    return tuple(kept)


def gm_lines(
    open_ones: Iterable[Mystery], action: str, scene: str, *, won: bool | None = None
) -> str:
    """What the GM gets to play with this move: the next clue, and the whole truth once the hero is
    close to it. The two the move has most to do with."""
    near = _stems(f"{action} {scene}")
    chosen = sorted(open_ones, key=lambda one: _closeness(one, near), reverse=True)[:2]
    # The boulder in the river has nothing to say in the office of dues.
    chosen = [one for one in chosen if _closeness(one, near)] or chosen[:1]
    if not chosen:
        return ""
    lines = []
    for one in chosen:
        left = [clue for number, clue in enumerate(one.clues) if number not in one.found]
        have = [clue for number, clue in enumerate(one.clues) if number in one.found]
        close = len(left) <= 1 or _CONFRONTS.search(action) is not None
        line = f"- {one.title}: "
        if close:
            line += (
                f"{one.truth} ({one.who}, {one.what}, is to be found at {one.where}.) It is over when "
                f"{one.done}."
            )
        else:
            line += (
                "somebody quite ordinary is behind it. Don't say who or why yet, and invent nobody."
            )
        if have:
            line += f" The hero has found out: {' '.join(have)}"
        line += (
            f" Next clue: {left[0]}" if left else " The hero knows enough: it can come to a head."
        )
        lines.append(line)
    how = {
        None: "When the hero asks somebody who could know, or looks in a likely place, they come on the "
        "next clue: the whole of it, in the words of whoever knows it or as a thing they can see. One "
        "clue at a time, and never the truth outright.",
        True: "This check is won: if the move could turn up the next clue, it does, the whole of it, in "
        "somebody's words or as a thing the hero can see. Never the truth outright.",
        False: "This check is lost, so no clue comes of it.",
    }[won]
    told = "\n".join(lines)
    return f"What is behind the quests, known to you alone:\n{told}\nWhatever you tell fits this. {how}\n\n"


def journal(session: Session, campaign_id: int) -> list[dict[str, Any]]:
    """For the player: the clues found, how many are left, and the truth once it's over."""
    status = {
        quest.title: quest.status
        for quest in session.exec(select(Quest).where(Quest.campaign_id == campaign_id)).all()
    }
    return [
        {
            "title": one.title,
            "clues": [one.clues[number] for number in one.found if number < len(one.clues)],
            "left": len(one.clues) - len(one.found),
            "truth": f"{one.truth} ({one.who}{f', {one.what}' if one.what else ''})"
            if status.get(one.title) in {"complete", "failed"} else "",
        }
        for one in mysteries(session, campaign_id).values()
        if one.title in status
    ]  # fmt: skip
