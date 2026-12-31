"""Weapons with a mind of their own (2024 rules: sentient magic items): one at a time, with a name, a way of
talking, and something it wants.

The game watches what the hero does and what the weapon makes of it. Please it, and its magic grows; cross
it, and it takes a Charisma save to be forgiven, or it's a lump of steel until it has got over it. It has its
say in the story, and the player can talk to it. What it can do for the hero is in its name in the pack, so
every rule that knows a +2 longsword knows this one."""

from __future__ import annotations

import json
import random
import re
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from sqlmodel import Session, col, select

from dndllm26.core.errors import ConflictError, ValidationError
from dndllm26.db.models import Character, Combatant, Encounter, GameEvent, Turn
from dndllm26.game.dice import RandomSource, roll_formula
from dndllm26.game.monsters import kind_of

if TYPE_CHECKING:
    from dndllm26.llm.client import ModelService

EVENT = "spirit"
GROWS = (
    (5, 2, 5),
    (12, 3, 11),
)  # so many points, the magic it has then, and the level of hero it takes
MAX_WORDS = 300
NAMES = (
    "Grief", "Old Reason", "Merrily", "Last Word", "Patience", "Argument", "Sister Cold", "Halfmoon", "Candour", "Thirst", "Good Morning",
    "Verdict", "Tomorrow", "Widow's Thanks", "Mild Regret", "The Understudy",
)  # fmt: skip
MANNERS = (
    "dry and very old, and tired of everybody's names", "cheerful at the worst moments", "formal, like a butler at a hanging",
    "boastful, and always about last century", "given to questions that it knows the answers to", "fond of swearing by saints nobody has heard of",
    "motherly, and unhappy about your boots", "short: three words will do, and six are a speech", "a snob about other weapons",
    "romantic, and easily moved by sunsets and executions",
)  # fmt: skip
VOICES = (
    "speaks aloud, to anybody who's near",
    "speaks inside its bearer's head, and nobody else hears it",
)


@dataclass(frozen=True)
class Purpose:
    wants: str
    likes: dict[str, tuple[int, str]]
    hates: dict[str, tuple[int, str]]


PURPOSES = {
    "rest": Purpose("wants the dead to lie still", {
        "undead": (2, "you put the dead back where they belong"), "fiend": (2, "you sent something back to where it came from"),
        "old_place": (1, "you brought some quiet to an old place")}, {"ran": (1, "you ran, and left things as they were")}),
    "heights": Purpose("was made to bring down dragons and giants, and thinks of little else", {
        "dragon": (4, "you brought down a dragon"), "giant": (3, "you brought down a giant"), "score": (2, "you finished what you'd begun"),
        "old_place": (1, "you went looking for something big")}, {"ran": (2, "you ran from a fight")}),
    "mercy": Purpose("has seen enough blood for nine lifetimes", {
        "spared": (2, "you let somebody live"), "truce": (4, "you made peace with an enemy"), "job": (1, "you did somebody a good turn")},
        {"killed": (1, "you killed somebody who could have lived")}),
    "justice": Purpose("wants to see the guilty in front of a judge", {
        "score": (3, "you settled it with somebody who had it coming"), "spared": (1, "you brought somebody in alive"),
        "job": (1, "you kept your word for honest pay")},
        {"robbed": (4, "you robbed a house"), "cheating": (4, "you were caught with a die in your palm"), "ran": (1, "you let them get away with it")}),
    "glory": Purpose("wants to be in songs, and has started on some of them itself", {
        "bout": (2, "you won in front of a crowd"), "feast": (2, "you came first, and people saw it"), "deed": (1, "you did something that'll be told"),
        "dragon": (3, "you brought down a dragon")}, {"ran": (3, "you ran, where people could see it"), "bout_lost": (1, "you lost in front of a crowd")}),
    "gold": Purpose("loves gold the way that other swords love oil", {
        "chart": (3, "you dug up a chest"), "chest": (1, "you opened a chest"), "robbed": (3, "you took what somebody else wasn't looking at"), "cleaned": (3, "you emptied somebody's purse"), "job": (1, "you were paid")},
        {"bout_lost": (2, "you lost a bet")}),
    "riddles": Purpose("can't leave a question alone, and hasn't met a door that it didn't want to understand", {
        "device": (3, "you solved it with your own head"), "chart": (3, "you read an old map as it wanted to be read"), "old_place": (2, "you went to the bottom of an old place")},
        {"broken": (3, "you took a hammer to something that only wanted an answer")}),
    "war": Purpose("is happiest when everybody is shouting", {
        "fight": (1, "you won a fight"), "score": (2, "you ended an old quarrel the right way"), "bout": (1, "you fought because you could")},
        {"truce": (3, "you talked, when you could have fought"), "ran": (3, "you ran from a fight")}),
}  # fmt: skip


@dataclass
class Spirit:
    began: int
    name: str
    weapon: str
    purpose: str
    voice: str
    manner: str
    charm: int  # its Charisma modifier
    day: int
    plus: int = 1
    points: int = 0
    sulks: bool = False
    upto: int = 0  # the last event it has made up its mind about
    fights: int = 0  # and the last fight
    story: list[tuple[int, str]] = field(default_factory=list)
    talk: list[dict[str, str]] = field(default_factory=list)

    @property
    def item(self) -> str:
        return f"{f'+{self.plus} ' if not self.sulks else ''}{self.weapon} called {self.name}"


# --- What is written down ----------------------------------------------------------------------------


def _write(session: Session, campaign_id: int, what: str, **facts: Any) -> None:
    from dndllm26.game.campaigns import add_event

    add_event(session, campaign_id, EVENT, {"what": what, **facts})
    session.flush()


def _fold(session: Session, campaign_id: int) -> Spirit | None:
    spirit: Spirit | None = None
    for row in session.exec(
        select(GameEvent)
        .where(GameEvent.campaign_id == campaign_id, GameEvent.event_type == EVENT)
        .order_by(col(GameEvent.id))
    ).all():
        one, day = json.loads(row.payload_json), 0
        day = int(one.get("day", 0))
        if one["what"] == "made":
            spirit = Spirit(int(row.id or 0), one["name"], one["weapon"], one["purpose"], one["voice"], one["manner"],
                            int(one["charm"]), day, upto=int(row.id or 0), fights=int(one.get("fights", 0)))  # fmt: skip
            continue
        if spirit is None:
            continue
        if one["what"] == "felt":
            spirit.points = max(-3, spirit.points + int(one["points"]))
            spirit.upto, spirit.fights = int(one["upto"]), int(one["fights"])
            if one.get("said"):
                spirit.story.append((day, one["said"]))
        elif one["what"] == "sulks":
            spirit.sulks = bool(one["on"])
            spirit.points = max(0, spirit.points) if not spirit.sulks else spirit.points
        elif one["what"] == "grew":
            spirit.plus = int(one["plus"])
            spirit.story.append((day, one["said"]))
        elif one["what"] == "talk":
            spirit.talk.append({"you": one["you"], "it": one["it"]})
    return spirit


def _party(session: Session, campaign_id: int) -> list[Character]:
    return list(
        session.exec(
            select(Character).where(Character.campaign_id == campaign_id).order_by(Character.id)
        ).all()
    )


def _bearer(session: Session, campaign_id: int, spirit: Spirit) -> tuple[Character, str] | None:
    """Who has it, and how it's written in their pack."""
    ending = f" called {spirit.name}".casefold()
    for one in _party(session, campaign_id):
        for item in json.loads(one.inventory_json or "[]"):
            if str(item).casefold().endswith(ending):
                return one, str(item)
    return None


def current(session: Session, campaign_id: int) -> Spirit | None:
    """The one that somebody in the party carries."""
    spirit = _fold(session, campaign_id)
    return spirit if spirit and _bearer(session, campaign_id, spirit) else None


def _rename(session: Session, campaign_id: int, spirit: Spirit) -> None:
    """Its magic is in its name: write down what it's worth now."""
    held = _bearer(session, campaign_id, spirit)
    if held is None or held[1] == spirit.item:
        return
    who, old = held
    pack = json.loads(who.inventory_json or "[]")
    who.inventory_json = json.dumps(
        [spirit.item if str(one) == old else one for one in pack], ensure_ascii=False
    )
    session.add(who)


def _tell(session: Session, campaign_id: int, line: str) -> None:
    session.add(Turn(campaign_id=campaign_id, speaker="System", content=line))


def _day(session: Session, campaign_id: int) -> int:
    from dndllm26.game.clock import current_time

    return current_time(session, campaign_id)[0]


# --- Finding one --------------------------------------------------------------------------------------


def one_for(session: Session, campaign_id: int, where: str, chance: float = 1.0) -> str:
    """A weapon with a mind, of the kind that the hero fights with, lying in this place: its name for the pack.
    '' when there isn't one, or when the party has one already. No commit."""
    from dndllm26.game.treasury import base_name
    from dndllm26.game.weapons import WEAPON_DICE, main_weapon

    dice = random.Random(f"spirit:{campaign_id}:{where}")
    if dice.random() >= chance or current(session, campaign_id) is not None:
        return ""
    made = [
        one for one in (
            json.loads(row) for row in session.exec(
                select(GameEvent.payload_json).where(
                    GameEvent.campaign_id == campaign_id, GameEvent.event_type == EVENT
                )
            ).all()
        ) if one["what"] == "made"
    ]  # fmt: skip
    if again := next((one for one in made if one.get("where") == where), None):
        return f"+1 {again['weapon']} called {again['name']}"
    hero = next((one for one in _party(session, campaign_id) if one.role == "protagonist"), None)
    weapon = base_name(main_weapon(hero)[0]) if hero else ""
    if weapon not in WEAPON_DICE:
        weapon = "dagger"
    known = {one["name"] for one in made}
    name = dice.choice([one for one in NAMES if one not in known] or list(NAMES))
    last = max((int(one) for one in session.exec(select(Encounter.id).where(Encounter.campaign_id == campaign_id)).all()), default=0)  # fmt: skip
    _write(
        session, campaign_id, "made", name=name, weapon=weapon, purpose=dice.choice(list(PURPOSES)), voice=dice.choice(VOICES),
        manner=dice.choice(MANNERS), charm=dice.choice((1, 2, 2, 3, 3, 4)), where=where, day=_day(session, campaign_id), fights=last,
    )  # fmt: skip
    return f"+1 {weapon} called {name}"


def introduce(session: Session, campaign_id: int) -> None:
    """Its first words, once it's in somebody's hands. No commit."""
    spirit = current(session, campaign_id)
    if spirit is None or spirit.story:
        return
    _rename(session, campaign_id, spirit)  # as it's written, and not as a pack would write it
    said = f"The {spirit.weapon} has a voice, and a name: {spirit.name}. It {PURPOSES[spirit.purpose].wants}."
    _write(session, campaign_id, "felt", points=0, said=said, day=_day(session, campaign_id), upto=spirit.upto, fights=spirit.fights)  # fmt: skip
    _tell(session, campaign_id, f"{said} You can talk to it, in the Journal.")


# --- What it makes of the hero ------------------------------------------------------------------------


def _happened(session: Session, campaign_id: int, spirit: Spirit) -> tuple[list[str], int, int]:
    """Everything since it last made up its mind, in its own terms."""
    from dndllm26.game.combat import enemy_key
    from dndllm26.game.mercy import fate_of

    tags: list[str] = []
    upto, fights = spirit.upto, spirit.fights
    for row in session.exec(
        select(GameEvent)
        .where(GameEvent.campaign_id == campaign_id, GameEvent.id > spirit.upto)
        .order_by(col(GameEvent.id))
    ).all():
        upto = int(row.id or upto)
        if row.event_type not in _TELLS:
            continue
        tag = _TELLS[row.event_type](json.loads(row.payload_json or "{}"))
        if tag:
            tags.append(tag)
    for fight in session.exec(
        select(Encounter)
        .where(Encounter.campaign_id == campaign_id, Encounter.id > spirit.fights, Encounter.status != "active")
        .order_by(col(Encounter.id))
    ).all():  # fmt: skip
        fights = int(fight.id or fights)
        if fight.name.startswith("The pit: "):
            continue  # that's a bout, and it has been counted
        if fight.status == "fled":
            tags.append("ran")
        if fight.status != "victory":
            continue
        tags.append("fight")
        for foe in session.exec(
            select(Combatant).where(Combatant.encounter_id == fight.id, Combatant.side == "enemy")
        ).all():
            fate, kind = fate_of(foe), kind_of(enemy_key(foe))
            if fate == "fled":
                continue
            if fate in {"knocked out", "surrendered", "talked down"}:
                tags.append("spared")
            elif kind in {"undead", "fiend", "dragon", "giant"}:
                tags.append(kind)
            elif kind == "humanoid":
                tags.append("killed")
    return tags, upto, fights


_TELLS: dict[str, Any] = {
    "job_paid": lambda _one: "job",
    "quest_completed": lambda _one: "job",
    "bout_over": lambda one: "bout" if one.get("won") else "bout_lost",
    "delve": lambda one: {"won": "old_place", "unsealed": "device" if one.get("how") == "solved" else "broken" if one.get("how") == "broken" else ""}.get(one.get("what"), ""),
    "feast_won": lambda _one: "feast",
    "chart_found": lambda _one: "chart",
    "treasure_found": lambda _one: "chest",
    "nemesis": lambda one: ("truce" if one.get("how") == "truce" else "score") if one.get("what") == "ended" else "",
    "bones_barred": lambda _one: "cheating",
    "crime_log": lambda one: "robbed" if one.get("what") == "job" else "",
    "bones_away": lambda one: "cleaned" if one.get("why") == "empty" else "",
    "deed_earned": lambda _one: "deed",
}  # fmt: skip


def reckon(session: Session, campaign_id: int, dice: RandomSource | None = None) -> None:
    """Between two moves: it makes up its mind about what has happened since. No commit."""
    spirit = current(session, campaign_id)
    if spirit is None:
        return
    introduce(session, campaign_id)
    tags, upto, fights = _happened(session, campaign_id, spirit)
    purpose = PURPOSES[spirit.purpose]
    liked = [purpose.likes[tag] for tag in dict.fromkeys(tags) if tag in purpose.likes]
    hated = [purpose.hates[tag] for tag in dict.fromkeys(tags) if tag in purpose.hates]
    if not tags:
        return
    points = sum(one[0] for one in liked) - sum(one[0] for one in hated)
    day = _day(session, campaign_id)
    why = max((hated if points < 0 else liked), key=lambda one: one[0], default=None)
    said = ""
    if points and why:
        said = f"{spirit.name} {'is pleased' if points > 0 else 'is cross'}: {why[1]}."
    _write(session, campaign_id, "felt", points=points, said=said, day=day, upto=upto, fights=fights)  # fmt: skip
    if not said:
        return
    after = _fold(session, campaign_id)
    assert after is not None
    if points < 0:
        _crossed(session, campaign_id, after, said, dice)
    elif after.sulks:
        _write(session, campaign_id, "sulks", on=False)
        after = _fold(session, campaign_id) or after
        _tell(
            session, campaign_id, f"{said} All is forgiven, and there's magic in the steel again."
        )
        _rename(session, campaign_id, after)
    else:
        _tell(session, campaign_id, said)
        _grow(session, campaign_id, after)


def _crossed(session: Session, campaign_id: int, spirit: Spirit, said: str, dice: RandomSource | None) -> None:  # fmt: skip
    """The book's conflict: a Charisma save against 12 and its own Charisma, or it won't help."""
    from dndllm26.game.scores import modifier

    held = _bearer(session, campaign_id, spirit)
    if held is None or spirit.sulks:
        _tell(session, campaign_id, said)
        return
    dc = 12 + spirit.charm
    natural = roll_formula("1d20", random_source=dice).total
    total = natural + modifier(held[0], "charisma")
    if total >= dc:
        _tell(
            session, campaign_id, f"{said} You talk it round (Charisma save {total} against {dc})."
        )
        return
    _write(session, campaign_id, "sulks", on=True)
    after = _fold(session, campaign_id) or spirit
    _rename(session, campaign_id, after)
    _tell(
        session, campaign_id,
        f"{said} It won't hear a word (Charisma save {total} against {dc}). Until you've made it up to {spirit.name}, it's a "
        f"plain {spirit.weapon}, and it lets you feel the weight.",
    )  # fmt: skip


def _grow(session: Session, campaign_id: int, spirit: Spirit) -> None:
    held = _bearer(session, campaign_id, spirit)
    level = held[0].level if held else 1
    best = max((plus for points, plus, needs in GROWS if spirit.points >= points and level >= needs), default=1)  # fmt: skip
    if best <= spirit.plus:
        return
    said = (
        f"{spirit.name} trusts you with more of what it can do: it's a +{best} {spirit.weapon} now."
    )
    _write(session, campaign_id, "grew", plus=best, said=said, day=_day(session, campaign_id))
    after = _fold(session, campaign_id) or spirit
    _rename(session, campaign_id, after)
    _tell(session, campaign_id, said)


# --- Told, shown and talked to ------------------------------------------------------------------------


def _mood(spirit: Spirit) -> str:
    if spirit.sulks:
        return "sulking"
    return "devoted" if spirit.points >= 12 else "fond of you" if spirit.points >= 5 else "civil" if spirit.points >= 0 else "cool"  # fmt: skip


def line_for(session: Session, campaign_id: int) -> str:
    """For the storyteller: it's there, and it has something to say."""
    spirit = current(session, campaign_id)
    if spirit is None:
        return ""
    held = _bearer(session, campaign_id, spirit)
    who = held[0].name if held else "The hero"
    lately = f" Lately: {spirit.story[-1][1]}" if spirit.story else ""
    return (
        f"{who} carries {spirit.name}, a {spirit.weapon} with a mind of its own. It {spirit.voice}. Its way of talking is {spirit.manner}. "
        f"It {PURPOSES[spirit.purpose].wants}, and it's {_mood(spirit)}.{lately} Now and then, and never more than once in a scene, it says a "
        "line of its own, in quotation marks. It does nothing else by itself."
    )


def view(session: Session, campaign_id: int) -> dict[str, Any] | None:
    spirit = current(session, campaign_id)
    if spirit is None:
        return None
    ahead = next((points for points, plus, _needs in GROWS if plus > spirit.plus), 0)
    return {
        "name": spirit.name, "weapon": spirit.weapon, "plus": 0 if spirit.sulks else spirit.plus, "wants": PURPOSES[spirit.purpose].wants,
        "likes": [text for _points, text in PURPOSES[spirit.purpose].likes.values()],
        "hates": [text for _points, text in PURPOSES[spirit.purpose].hates.values()],
        "voice": spirit.voice, "manner": spirit.manner, "mood": _mood(spirit), "sulks": spirit.sulks, "points": max(0, spirit.points),
        "next": ahead, "story": [{"day": day, "text": text} for day, text in spirit.story][-6:], "talk": spirit.talk[-4:],
    }  # fmt: skip


def talk_prompt(session: Session, campaign_id: int, spirit: Spirit, words: str) -> tuple[str, str]:
    from dndllm26.game.campaigns import build_campaign_context

    context = build_campaign_context(session, campaign_id, turn_limit=6)
    hero = next((one for one in context.characters if one.role == "protagonist"), None)
    system = (
        f"You are {spirit.name}, a {spirit.weapon} with a mind of its own, in a fantasy adventure. Your way of talking is {spirit.manner}. "
        f"You {re.sub(r'^(wants|was|has|loves|can.t|is)', _first_person, PURPOSES[spirit.purpose].wants)}. You belong to "
        f"{hero.name if hero else 'a hero'}, and you're {_mood(spirit).replace('of you', 'of them')} towards them. Answer as the {spirit.weapon}, "
        "in the first person, in at most 60 words. Speak only: no narration, no actions, no stage directions. You know what your bearer "
        "knows and no more. You make no promises about gold, magic or what happens next."
    )
    recent = "\n".join(
        f"{turn.speaker}: {' '.join(turn.content.split())[:300]}" for turn in context.turns[-5:]
    )
    said = "\n".join(
        f"Bearer: {one['you']}\n{spirit.name}: {one['it']}" for one in spirit.talk[-3:]
    )
    felt = " ".join(text for _day_, text in spirit.story[-3:])
    user = (
        f"Where you are: {context.world.current_location}.\nWhat has just happened:\n{recent or 'Nothing yet.'}\n\n"
        f"What you've made of your bearer lately: {felt or 'nothing yet'}\n\n{f'You were talking:{chr(10)}{said}{chr(10)}{chr(10)}' if said else ''}"
        f"Your bearer says to you: {words}"
    )
    return system, user


def _first_person(found: re.Match[str]) -> str:
    return {"wants": "want", "was": "were", "has": "have", "loves": "love", "is": "are"}.get(
        found[0], found[0]
    )


async def talk(session: Session, models: ModelService, campaign_id: int, words: str) -> str:
    """The player says something to it, and it answers. Nothing of this moves the story."""
    words = " ".join(words.split())[:MAX_WORDS]
    if not words:
        raise ValidationError("Say something to it.")
    spirit = current(session, campaign_id)
    if spirit is None:
        raise ConflictError("Nothing in your pack talks.")
    system, user = talk_prompt(session, campaign_id, spirit, words)
    answer = await models.chat_text(
        system, user, model=models.chat_model or None, temperature=0.8, num_predict=160
    )
    answer = re.sub(rf"^{re.escape(spirit.name)}:\s*", "", " ".join(answer.split()))
    answer = answer.strip().strip('"“”').strip()[:600]
    _write(session, campaign_id, "talk", you=words, it=answer)
    session.commit()
    return answer


__all__: Sequence[str] = ("current", "introduce", "line_for", "one_for", "reckon", "talk", "view")
