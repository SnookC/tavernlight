"""Letters to the people that the hero has met, and what they write back. A town is left behind and its people with it, unless one of them has a pen.
An answer takes the days that a coach takes; somebody for whom the hero has worked may write without being asked."""

from __future__ import annotations

import json
import logging
import re
from typing import Any

from pydantic import BaseModel, ConfigDict
from sqlalchemy.engine import Engine
from sqlmodel import Session, col, select

from dndllm26.core.errors import AppError, ConflictError, NotFoundError, ValidationError
from dndllm26.db.models import Character, GameEvent, NpcMemory, Turn, WorldState
from dndllm26.game.clock import current_time
from dndllm26.llm.client import ModelService

logger = logging.getLogger(__name__)

SENT = "letter_sent"
WRITTEN = "letter_written"  # there's an answer, and it's on the road
CAME = "letter_came"
READ = "letter_read"
PRICE = 20  # two silver
LONGEST = 1200
AT_ONCE = 3  # letters on the road at one time
UNASKED_EVERY = 4  # days between letters that nobody asked for


class LetterOutput(BaseModel):
    """What somebody writes to the hero."""

    model_config = ConfigDict(extra="forbid")

    letter: str
    feels: str


def _rows(session: Session, campaign_id: int, kind: str) -> list[tuple[int, dict[str, Any]]]:
    return [
        (one.id or 0, json.loads(one.payload_json or "{}"))
        for one in session.exec(
            select(GameEvent).where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == kind).order_by(col(GameEvent.id))
        ).all()
    ]  # fmt: skip


def _write(session: Session, campaign_id: int, kind: str, **facts: Any) -> None:
    from dndllm26.game.campaigns import add_event

    add_event(session, campaign_id, kind, facts)
    session.flush()


def _first(name: str) -> str:
    from dndllm26.game.bonds import first_name

    return first_name(name)


def _hero(session: Session, campaign_id: int) -> Character | None:
    return session.exec(
        select(Character).where(Character.campaign_id == campaign_id, Character.role == "protagonist")
    ).first()  # fmt: skip


_A_NAME = re.compile(r"^(?:[A-Z][\w'’-]+)(?: (?:of|the|van|von|de|al-|ibn|bint|[A-Z][\w'’-]*))*$")
_NO_NAME = re.compile(r"^(?:The|A|An|Old Man|Old Woman|Guard|Guards|Villagers?|Stranger)\b")


def people(session: Session, campaign_id: int) -> list[NpcMemory]:
    """Whom one can write to: whoever has a name, is alive and isn't standing here."""
    from dndllm26.game.npc_memory import _remembered, _slain

    dead = _slain(session, campaign_id)
    state = session.exec(select(WorldState).where(WorldState.campaign_id == campaign_id)).first()
    here = {
        one.partition(",")[0].partition(":")[0].strip().casefold()
        for one in (json.loads(state.npcs_json or "[]") if state else [])
    }
    return [
        one for one in _remembered(session, campaign_id)
        if _A_NAME.match(one.name) and not _NO_NAME.match(one.name)
        and one.name.casefold() not in dead and one.name.casefold() not in here
    ][:16]  # fmt: skip


def _why_not(session: Session, campaign_id: int) -> str:
    """Why nobody can take a letter just now, or ''."""
    from dndllm26.game.combat import active_encounter
    from dndllm26.game.delves.run import place_name
    from dndllm26.game.ships.voyage import place_at_sea

    if active_encounter(session, campaign_id):
        return "First the fight."
    if place_name(session, campaign_id):
        return "Nobody collects letters down here."
    if place_at_sea(session, campaign_id):
        return "The next coach stops at a harbor."
    return ""


def _on_the_road(session: Session, campaign_id: int) -> list[tuple[int, dict[str, Any]]]:
    """Letters of the hero's that nobody has answered yet, as far as the hero knows."""
    came = {one.get("answers") for _id, one in _rows(session, campaign_id, CAME)}
    return [(id_, one) for id_, one in _rows(session, campaign_id, SENT) if id_ not in came]


def send(session: Session, campaign_id: int, to: str, text: str) -> int:
    """The hero's letter goes off. Returns its number."""
    hero = _hero(session, campaign_id)
    text = re.sub(r"\n{2,}", "\n", text.strip().replace('"', "'").replace("“", "'").replace("”", "'"))  # fmt: skip
    if hero is None:
        raise NotFoundError("Nobody is here to write.")
    if why := _why_not(session, campaign_id):
        raise ConflictError(why)
    known = next((one for one in people(session, campaign_id) if one.name.casefold() == to.strip().casefold()), None)  # fmt: skip
    if known is None:
        raise NotFoundError("You can write to people you've met who aren't here with you.")
    if len(text) < 3:
        raise ValidationError("Write something first.")
    if len(text) > LONGEST:
        raise ValidationError(f"A letter holds {LONGEST:,} characters.")
    road = _on_the_road(session, campaign_id)
    if any(one["to"] == known.name for _id, one in road):
        raise ConflictError(f"Your last letter to {known.name} is still on its way.")
    if len(road) >= AT_ONCE:
        raise ConflictError("Three letters are on their way already. Wait for an answer first.")
    from dndllm26.game.inventory import apply_inventory_changes
    from dndllm26.game.market import price_text, purse_copper, purse_text

    if purse_copper(hero) < PRICE:
        raise ConflictError(f"The coach takes {price_text(PRICE)}, and you have {purse_text(hero)}.")  # fmt: skip
    hero.inventory_json = json.dumps(
        apply_inventory_changes(json.loads(hero.inventory_json or "[]"), [], [f"{PRICE} cp"])
    )
    session.add(hero)
    day = current_time(session, campaign_id)[0]
    days = 1 + sum(map(ord, known.name)) % 3
    _write(session, campaign_id, SENT, to=known.name, text=text, day=day, due=day + days)
    line = f"Your letter to {known.name} goes off with the coach, for {price_text(PRICE)}. An answer takes {days} day{'s' if days > 1 else ''} or so."
    session.add(Turn(campaign_id=campaign_id, speaker="System", content=line))
    return _rows(session, campaign_id, SENT)[-1][0]


# --- What they write ------------------------------------------------------------------------------------------------

_NO_TIME = {
    "hostile": "I have your letter. I've read it to the dog, who thinks as I do. Don't write again.",
    "wary": "Your letter has come. I don't know yet what to make of it, or of you, so I'll say only that it came, and that I have kept it.",
    "neutral": "Thank you for your letter. There's little to tell: it has rained, the bread has gone up again, and two people have asked me whether I know you. I said a little.",
    "friendly": "Your letter came this morning, and I've read it twice, once standing up. All's well here. Somebody has put a chair by the door for you, and nobody admits to it.",
    "loyal": "I had your letter in my apron all day, and was no use to anybody. Write again, and longer. If there's trouble, don't write, come. The key is where it always is.",
}


def _what_they_said(session: Session, campaign_id: int, who: str) -> str:
    from dndllm26.game.said_before import who_says_what

    scenes = session.exec(
        select(Turn.content).where(Turn.campaign_id == campaign_id, Turn.speaker == "DM").order_by(col(Turn.id).desc()).limit(120)
    ).all()  # fmt: skip
    lines = [said for scene in scenes for name, said in who_says_what(scene, [who]) if name == who]
    return " ".join(f"“{' '.join(one.split())}”" for one in lines[:5])[:900]


def _asked(session: Session, campaign_id: int, who: NpcMemory, mine: str, about: str) -> tuple[str, str]:  # fmt: skip
    hero = _hero(session, campaign_id)
    assert hero is not None
    state = session.exec(select(WorldState).where(WorldState.campaign_id == campaign_id)).first()
    notes = "; ".join(json.loads(who.notes_json or "[]"))
    before = "\n".join(
        f"{one['name']} wrote: {one['text']}" for _id, one in _rows(session, campaign_id, CAME) if one["name"] == who.name
    )[-900:]  # fmt: skip
    system = (
        "You write letters for people in a tabletop adventure, in their own voice. Return only data matching the supplied JSON schema. "
        "The letter is plain text: no headings, no quotation marks, no stage directions."
    )
    user = f"""
{who.name} writes a letter to {hero.name}, {hero.ancestry} {hero.character_class}, whom they've met.
How {who.name} feels about {hero.name}: {who.attitude}{f" ({notes})" if notes else ""}.
What {who.name} has said to {hero.name} so far: {_what_they_said(session, campaign_id, who.name) or "not much"}
{f"Earlier letters:{chr(10)}{before}" if before else ""}
What the hero is after at the moment: {state.active_objective if state else "nothing much"}
{f"{hero.name} has written to them:{chr(10)}{mine}" if mine else f"Nobody has asked for this letter. Why {who.name} writes: {about}"}

letter: forty to ninety words, from {who.name}, in the first person. {"It answers what was asked or told, each point of it, as far as they'd know." if mine else "It tells what has become of it since."} It has one small, particular thing in it that only somebody who lives there would write: an animal, a neighbor, the price of something, a thing on the table. They write the way they talk, and the way they feel. It promises no money, sends nothing along, offers no quest and gives away no secret that they've been keeping. If they don't know something, they say so. Begin with the first sentence, not with a greeting, and leave the name at the end out.
feels: warmer, colder or the same: how {who.name} feels about {hero.name} {"after reading what was written to them" if mine else "now"}.
""".strip()
    return system, user


def _kept(text: str, who: str, hero: str) -> str:
    text = text.strip().strip("“”\"'").replace('"', "'").replace("“", "'").replace("”", "'")
    lines = [" ".join(one.split()) for one in re.split(r"\n+", text) if one.strip()]
    if lines and re.match(r"^(?:my )?(?:dear(?:est)?|to|hello|hail|greetings)\b[^.!?]{0,50}[,.!:]?$", lines[0], re.I):  # fmt: skip
        lines = lines[1:]
    close = re.compile(rf"^(?:[\w ,']{{0,40}},? ?)?{re.escape(who.split()[0])}(?: [\w'’-]+){{0,3}}[.,]?$|^(?:yours|sincerely|warmly|regards|with)\b[^.!?]{{0,40}}$", re.I)  # fmt: skip
    while lines and close.match(lines[-1]):
        lines.pop()
    text = "\n".join(lines)
    text = re.sub(rf"^(?:My )?(?:Dear(?:est)?|Hello|Greetings,?) {re.escape(hero.split()[0])}[^,.!:]{{0,30}}[,.!:] *", "", text)  # fmt: skip
    text = re.sub(rf"\s*[—–-]+\s*{re.escape(who.split()[0])}[\w '’-]*\.?$", "", text).strip()
    if text and text[-1] not in ".!?'":
        text = text[: max(text.rfind(mark) for mark in ".!?") + 1]
    return text[:1].upper() + text[1:]


async def answer(engine: Engine, models: ModelService, campaign_id: int, letter: int) -> None:
    """Right after it's been sent: what they'll write is worked out now, and comes when it comes."""
    with Session(engine) as session:
        sent = next((one for id_, one in _rows(session, campaign_id, SENT) if id_ == letter), None)
        written = any(one.get("answers") == letter for _id, one in _rows(session, campaign_id, WRITTEN))  # fmt: skip
    if sent and not written:
        await _compose(engine, models, campaign_id, sent["to"], mine=sent["text"], answers=letter, due=sent["due"])  # fmt: skip


async def _compose(engine: Engine, models: ModelService, campaign_id: int, name: str, *, due: int, mine: str = "", about: str = "", answers: int = 0) -> None:  # fmt: skip
    try:
        with Session(engine) as session:
            who = _known(session, campaign_id, name)
            hero = _hero(session, campaign_id)
            if who is None or hero is None:
                return
            system, user = _asked(session, campaign_id, who, mine, about)
            called = hero.name
        found = await models.chat_structured(
            system, user, LetterOutput, model=models.utility_model, temperature=0.8, num_predict=420
        )  # fmt: skip
        text = _kept(found.letter, name, called)
        if not 12 <= len(text.split()) <= 180:
            return
        with Session(engine) as session:
            _write(session, campaign_id, WRITTEN, name=name, text=text, feels=found.feels.casefold().strip(" ."), answers=answers, due=due, about=about)  # fmt: skip
            session.commit()
    except AppError as error:
        logger.info("No letter written: %s", error)
    except Exception:
        logger.exception("Writing a letter failed")


def _known(session: Session, campaign_id: int, name: str) -> NpcMemory | None:
    return next(
        (
            one for one in session.exec(select(NpcMemory).where(NpcMemory.campaign_id == campaign_id)).all()
            if one.name.casefold() == name.casefold()
        ), None,
    )  # fmt: skip


async def think_of_the_hero(engine: Engine, models: ModelService, campaign_id: int) -> bool:
    """Somebody whom the hero has worked for sits down and writes, some days later."""
    try:
        with Session(engine) as session:
            found = _somebody_writes(session, campaign_id)
    except Exception:
        logger.exception("Looking for somebody to write failed")
        return False
    if found is None:
        return False
    name, about, due = found
    await _compose(engine, models, campaign_id, name, about=about, due=due)
    return True


def _somebody_writes(session: Session, campaign_id: int) -> tuple[str, str, int] | None:
    from dndllm26.game.jobs import PAID, TAKEN

    day = current_time(session, campaign_id)[0]
    unasked = [one for _id, one in _rows(session, campaign_id, WRITTEN) if not one.get("answers")]
    if any(day - one["due"] < UNASKED_EVERY for one in unasked) or _why_not(session, campaign_id):
        return None
    wrote = {one["about"] for one in unasked}
    jobs = {one["title"]: one for _id, one in _rows(session, campaign_id, TAKEN)}
    away = {one.name.casefold() for one in people(session, campaign_id)}
    for _id, paid in reversed(_rows(session, campaign_id, PAID)[-4:]):
        job = jobs.get(paid["title"])
        if job is None or job["who"].casefold() not in away:
            continue
        about = hero_did(job)
        if about not in wrote:
            return job["who"], about, day + 1
    return None


def hero_did(job: dict[str, Any]) -> str:
    return f"the hero has done the job “{job['title']}” for them, and has been paid. It was this: {str(job.get('pitch', '')).strip()} It was done when {job.get('done', 'it was done')}."


_WARMER = ("hostile", "wary", "neutral", "friendly")


def _moved(who: NpcMemory, feels: str) -> None:
    """A letter can turn a stranger into a friend, and no more than that."""
    if who.attitude not in _WARMER:
        return
    at = _WARMER.index(who.attitude)
    if "warm" in feels and at < 3:
        who.attitude = _WARMER[at + 1]
    elif "cold" in feels and at:
        who.attitude = _WARMER[at - 1]


def arrive(session: Session, campaign_id: int) -> None:
    """After a scene: what's due by now has come. No commit."""
    day = current_time(session, campaign_id)[0]
    came = {one.get("letter") for _id, one in _rows(session, campaign_id, CAME)}
    written = [(id_, one) for id_, one in _rows(session, campaign_id, WRITTEN) if id_ not in came]
    due = [(id_, one) for id_, one in written if one["due"] <= day]
    answered = {one.get("answers") for _id, one in _rows(session, campaign_id, WRITTEN)}
    for id_, sent in _on_the_road(session, campaign_id):
        if sent["due"] < day and id_ not in answered:  # nobody could be asked what they'd write
            who = _known(session, campaign_id, sent["to"])
            if who is not None:
                due.append((0, {"name": who.name, "text": _NO_TIME.get(who.attitude, _NO_TIME["neutral"]), "feels": "", "answers": id_}))  # fmt: skip
    if not due or _why_not(session, campaign_id):
        return
    from dndllm26.game.npc_memory import _slain

    dead = _slain(session, campaign_id)
    id_, one = due[0]  # one a day is an event; two are the post
    who = _known(session, campaign_id, one["name"])
    gone = who is None or one["name"].casefold() in dead
    _write(
        session, campaign_id, CAME, name=one["name"], text="" if gone else one["text"], answers=one.get("answers", 0), letter=id_, day=day,
    )  # fmt: skip
    if gone:
        return
    if who is not None and one.get("answers"):
        _moved(who, one["feels"])
        session.add(who)
    session.add(Turn(campaign_id=campaign_id, speaker="System", content=f"A letter has come for you, from {one['name']}."))  # fmt: skip


def mark_read(session: Session, campaign_id: int, letter: int) -> None:
    if all(id_ != letter for id_, _one in _rows(session, campaign_id, CAME)):
        raise NotFoundError("There's no such letter.")
    if all(one["letter"] != letter for _id, one in _rows(session, campaign_id, READ)):
        _write(session, campaign_id, READ, letter=letter)


def _paper(id_: int, one: dict[str, Any], sent: dict[int, dict[str, Any]], read: set[int]) -> dict[str, Any]:  # fmt: skip
    mine = sent.get(one.get("answers", 0), {})
    return {
        "id": id_, "kind": "letter", "title": f"A letter from {one['name']}", "from": one["name"], "text": one["text"], "signed": _first(one["name"]),
        "day": one["day"], "mine": mine.get("text", ""), "new": id_ not in read,
    }  # fmt: skip


def view(session: Session, campaign_id: int) -> dict[str, Any]:
    """For the journal: what has come, what's on its way, and to whom one can write."""
    read = {one["letter"] for _id, one in _rows(session, campaign_id, READ)}
    sent = dict(_rows(session, campaign_id, SENT))
    letters = [_paper(id_, one, sent, read) for id_, one in _rows(session, campaign_id, CAME) if one["text"]]  # fmt: skip
    road = _on_the_road(session, campaign_id)
    busy = {one["to"] for _id, one in road}
    return {
        "letters": letters[::-1][:40],
        "on_the_way": [{"to": one["to"], "day": one["day"], "text": one["text"]} for _id, one in road],
        "people": [{"name": one.name, "attitude": one.attitude} for one in people(session, campaign_id) if one.name not in busy],
        "why_not": _why_not(session, campaign_id) or ("Three letters are on their way already." if len(road) >= AT_ONCE else ""),
        "price": "2 sp",
    }  # fmt: skip


def written_between(session: Session, campaign_id: int) -> tuple[tuple[str, str, str], ...]:
    """For the storyteller: (who, what the hero wrote, what they wrote), newest first."""
    sent = dict(_rows(session, campaign_id, SENT))
    came = _rows(session, campaign_id, CAME)
    return tuple(
        (one["name"], sent.get(one.get("answers", 0), {}).get("text", ""), one["text"])
        for _id, one in came[::-1][:8]
        if one["text"]
    )


def letters_line(action: str, scene: str, letters: tuple[tuple[str, str, str], ...]) -> str:
    from dndllm26.game.jobs import is_called

    for who, mine, theirs in letters:
        if is_called(who, action) or is_called(who, scene):
            first = f"The hero has written to {who}: “{' '.join(mine.split())[:400]}” " if mine else ""  # fmt: skip
            return f"{first}{who} has written to the hero: “{' '.join(theirs.split())[:500]}” Both remember it, and {who} may come back to it."
    return ""
