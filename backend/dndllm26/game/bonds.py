"""The people who travel with the hero, and what's between them.

Loyalty is the Dungeon Master's Guide's: at most the highest Charisma in the party, half of that to begin with, up or
down by 1d4 when somebody stands by them or lets them down, and at nothing they go. Everyone has a story that they
don't tell at first (tales.py). They tell it by the fire, in three parts, and then they ask for something."""

from __future__ import annotations

import json
import random
import re
from dataclasses import dataclass, field
from typing import Any

from sqlmodel import Session, col, select

from dndllm26.core.errors import ConflictError, NotFoundError, ValidationError
from dndllm26.db.models import Character, GameEvent, Turn, WorldState
from dndllm26.game.dice import RandomSource, roll_formula
from dndllm26.game.tales import BY_KEY, TALES, Tale

EVENT = "bond"
DONE = "bond_done"  # the dice were rolled for it, so it can't be taken back
STEPS = ("hint", "truth", "ask")
APART = 2  # days between one evening's talk and the next
PATIENCE = 20  # days that somebody waits before they stop hoping
TIERS = ((17, 40), (11, 15), (5, 4), (1, 1))
LESSONS = ("tough", "alert", "savage_attacker", "lucky", "healer")


@dataclass
class Bond:
    who: int
    name: str
    tale: str
    loyalty: int
    began: int
    step: int = 0
    last: int = 0  # the day they last spoke of it
    waited: bool = False
    ended: str = ""  # "good" or "poor"
    story: list[dict[str, Any]] = field(default_factory=list)


# --- What is written down -----------------------------------------------------------------------------


def _write(session: Session, campaign_id: int, kind: str = EVENT, **facts: Any) -> None:
    from dndllm26.game.campaigns import add_event

    add_event(session, campaign_id, kind, facts)
    session.flush()


def _fold(session: Session, campaign_id: int) -> dict[int, Bond]:
    bonds: dict[int, Bond] = {}
    for row in session.exec(
        select(GameEvent.payload_json)
        .where(GameEvent.campaign_id == campaign_id, col(GameEvent.event_type).in_((EVENT, DONE)))
        .order_by(col(GameEvent.id))
    ).all():
        one = json.loads(row)
        who, what = int(one["who"]), one["what"]
        if what == "met":
            bonds[who] = Bond(who, one["name"], one["tale"], int(one["loyalty"]), int(one["day"]), last=int(one["day"]))  # fmt: skip
            continue
        bond = bonds.get(who)
        if bond is None:
            continue
        if what == "told":
            bond.step, bond.last = int(one["step"]), int(one["day"])
            bond.story.append({"day": bond.last, "text": getattr(BY_KEY[bond.tale], STEPS[bond.step - 1]), "said": True})  # fmt: skip
        elif what == "loyalty":
            bond.loyalty = int(one["now"])
            bond.waited = bond.waited or bool(one.get("waited"))
            bond.story.append({"day": int(one["day"]), "text": one["said"], "said": False})
        elif what == "ended":
            bond.ended = one["how"]
            bond.story.append(
                {"day": int(one["day"]), "text": one["said"], "said": False, "end": True}
            )
    return bonds


def _party(session: Session, campaign_id: int) -> list[Character]:
    return list(
        session.exec(
            select(Character).where(Character.campaign_id == campaign_id).order_by(col(Character.id))
        ).all()
    )  # fmt: skip


def friends(session: Session, campaign_id: int) -> list[Character]:
    """Who travels along for the hero's sake. Whoever is paid by the day keeps their story to themselves."""
    from dndllm26.game.hirelings import wage_of

    return [one for one in _party(session, campaign_id) if one.role == "companion" and not wage_of(one)]  # fmt: skip


def most_loyal(session: Session, campaign_id: int) -> int:
    return max((int(one.charisma) for one in _party(session, campaign_id)), default=10)


_TITLES = frozenset("sister brother father mother sir lady lord dame captain old the master mistress uncle aunt big little saint".split())  # fmt: skip


def first_name(name: str) -> str:
    first = name.split()[0] if name.split() else name
    return name if first.casefold().rstrip(".") in _TITLES else first


def _day(session: Session, campaign_id: int) -> int:
    from dndllm26.game.clock import current_time

    return current_time(session, campaign_id)[0]


def _tell(session: Session, campaign_id: int, line: str) -> None:
    session.add(Turn(campaign_id=campaign_id, speaker="System", content=line))


def _tale_for(campaign_id: int, one: Character, gone: set[str]) -> Tale:
    dice = random.Random(f"tale:{campaign_id}:{one.name}")
    left = [tale for tale in TALES if tale.key not in gone] or list(TALES)
    own = [tale for tale in left if one.character_class in tale.suits]
    anybody = [tale for tale in left if not tale.suits]
    return dice.choice(own + anybody or left)


def meet(session: Session, campaign_id: int) -> dict[int, Bond]:
    """Everybody who's here has a story, from the day that somebody first takes notice. No commit."""
    bonds = _fold(session, campaign_id)
    half = most_loyal(session, campaign_id) // 2
    for one in friends(session, campaign_id):
        if one.id in bonds:
            continue
        tale = _tale_for(campaign_id, one, {bond.tale for bond in bonds.values()})
        _write(session, campaign_id, what="met", who=one.id, name=one.name, tale=tale.key, loyalty=half, day=_day(session, campaign_id))  # fmt: skip
        bonds = _fold(session, campaign_id)
    return bonds


# --- By the fire --------------------------------------------------------------------------------------


def by_the_fire(session: Session, campaign_id: int) -> str:
    """The evening of a long rest: at most one of them says something, or goes. What the game writes. No commit."""
    here = [one for one in friends(session, campaign_id) if one.current_hp > 0]
    if not here:
        return ""
    bonds, day = meet(session, campaign_id), _day(session, campaign_id)
    for one in here:
        bond = bonds[one.id or 0]
        if bond.loyalty <= 0:
            return _goes(session, campaign_id, one)
    asked = [bonds[one.id or 0] for one in here if bonds[one.id or 0].step == 3 and not bonds[one.id or 0].ended]  # fmt: skip
    for bond in asked:
        if not bond.waited and day - bond.last >= PATIENCE:
            place = BY_KEY[bond.tale].place
            return moved(session, campaign_id, bond.who, -roll_formula("1d4").total, f"{bond.name} hasn't said another word about {place}.", waited=True)  # fmt: skip
    ready = [
        bond for bond in (bonds[one.id or 0] for one in here)
        if bond.step < 3 and day - bond.last >= APART and not (bond.step == 2 and asked)
    ]  # fmt: skip
    if not ready:
        return ""
    bond = min(ready, key=lambda one: (one.last, one.step, one.who))
    _write(session, campaign_id, what="told", who=bond.who, step=bond.step + 1, day=day)
    line = f"{bond.name}, by the fire: “{getattr(BY_KEY[bond.tale], STEPS[bond.step])}”"
    _tell(session, campaign_id, line)
    return line


def _goes(session: Session, campaign_id: int, one: Character) -> str:
    from dndllm26.game.recruits import dismiss

    line = (
        f"In the morning {one.name}'s blanket is folded and cold. There's no letter. Whatever it was that kept "
        f"{one.name} on this road, there's none of it left."
    )
    _tell(session, campaign_id, line)
    dismiss(session, campaign_id, one.name)
    return line


def moved(session: Session, campaign_id: int, who: int, by: int, said: str, *, waited: bool = False) -> str:  # fmt: skip
    """Somebody thinks better or worse of the hero. No commit."""
    bond = meet(session, campaign_id).get(who)
    if bond is None or not by:
        return ""
    now = max(0, min(most_loyal(session, campaign_id), bond.loyalty + by))
    shown = f" (Loyalty {bond.loyalty} → {now}.)" if now != bond.loyalty else ""
    _write(session, campaign_id, what="loyalty", who=who, now=now, said=said, day=_day(session, campaign_id), waited=waited)  # fmt: skip
    line = f"{said}{shown}"
    if now == 0 and bond.loyalty:
        line += f" {bond.name} is looking down the road that you came by."
    _tell(session, campaign_id, line)
    return line


def left_behind(session: Session, campaign_id: int, names: list[str]) -> None:
    """The hero ran, and they were on the ground. No commit."""
    for one in friends(session, campaign_id):
        if one.name in names:
            moved(session, campaign_id, one.id or 0, -roll_formula("1d4").total, f"You ran, and {one.name} was on the ground.")  # fmt: skip


def a_gift(session: Session, campaign_id: int, who: int, item: str) -> None:
    """Something with magic in it, out of the hero's own hands: once for every such thing. No commit."""
    from dndllm26.game.treasury import identify

    found = identify(item)
    if found is None or found.kind in {"potion", "ammunition"} or found.curse:
        return
    one = session.get(Character, who)
    if one is None or one not in friends(session, campaign_id):
        return
    said = f"{one.name} turns the {item} over, twice, and doesn't know what to say."
    if any(part["text"] == said for part in meet(session, campaign_id)[who].story):
        return
    moved(session, campaign_id, who, 1, said)


# --- Going there together -----------------------------------------------------------------------------

_SMALL = {"the", "a", "at", "of", "on", "with", "no", "old", "s"}


def _words(text: str) -> set[str]:
    return set(re.findall(r"[a-z]+", text.casefold().replace("'", "").replace("’", ""))) - _SMALL


def at_the_place(session: Session, campaign_id: int, place: str) -> bool:
    """The hero is there, by the story's own name for where they are, or has just said that they go."""
    state = session.exec(select(WorldState).where(WorldState.campaign_id == campaign_id)).first()
    wanted = _words(place)
    if state and wanted <= _words(state.current_location):
        return not state.current_location.casefold().startswith("the road to")
    last = session.exec(
        select(Turn.content).where(Turn.campaign_id == campaign_id, Turn.speaker == "Player")
        .order_by(col(Turn.id).desc())
    ).first()  # fmt: skip
    return bool(last) and place.casefold() in last.casefold() and bool(re.search(r"\bwe go with\b", last, re.I))  # fmt: skip


def _price(gold: int, level: int) -> int:
    return gold * next(times for least, times in TIERS if level >= least)


def go(
    session: Session, campaign_id: int, who: int, way: int, dice: RandomSource | None = None
) -> str:
    """They've come all this way, and it's time. One try, and what comes of it stands."""
    from dndllm26.game.combat import active_encounter
    from dndllm26.game.deeds import award_deeds
    from dndllm26.game.evening.common import check, coins, hero_of
    from dndllm26.game.gm_memory import rule_fact
    from dndllm26.game.inspiration import award_inspiration
    from dndllm26.game.market import purse_copper
    from dndllm26.game.progression import _require_idle, playable_campaign

    playable_campaign(session, campaign_id)
    _require_idle(session, campaign_id)
    if active_encounter(session, campaign_id):
        raise ConflictError("Not in the middle of a fight.")
    bond, one = _fold(session, campaign_id).get(who), session.get(Character, who)
    hero = hero_of(session, campaign_id)
    if bond is None or one is None or hero is None or one.campaign_id != campaign_id:
        raise NotFoundError("They aren't with you.")
    tale = BY_KEY[bond.tale]
    if bond.ended or bond.step < 3:
        raise ConflictError(f"{one.name} hasn't asked you for anything." if not bond.ended else "That's done.")  # fmt: skip
    if not at_the_place(session, campaign_id, tale.place):
        raise ConflictError(f"It's {tale.place} that {one.name} spoke of. Go there first.")
    if one.current_hp <= 0 or hero.current_hp <= 0:
        raise ConflictError("Not while one of you is on the ground.")
    if not 0 <= way < len(tale.ways):
        raise ValidationError("There's no such way to go about it.")
    chosen = tale.ways[way]
    if chosen.who == "gold":
        price = _price(chosen.gold, hero.level)
        if purse_copper(hero) < price * 100:
            raise ConflictError(f"That takes {price:,} gp, and you haven't got it.")
        coins(hero, -price)
        session.add(hero)
        won, how = True, f"You put {price:,} gp on the table."
    else:
        roller = one if chosen.who == "companion" else hero
        total, shown = check(roller, chosen.skill, dice, edge=chosen.who == "companion")
        won = total >= chosen.dc
        helped = ", with you there to help" if chosen.who == "companion" else ""
        how = f"{roller.name}{helped}: {shown} against {chosen.dc}."
    ending = ((chosen.good or tale.good) if won else (chosen.poor or tale.poor)).format(
        name=first_name(one.name)
    )
    label = chosen.label.format(name=first_name(one.name))
    _tell(session, campaign_id, f"{tale.title}. {tale.there.format(name=first_name(one.name))}")
    _tell(session, campaign_id, f"{label}. {how}")
    _tell(session, campaign_id, ending)
    day = _day(session, campaign_id)
    _write(session, campaign_id, DONE, what="ended", who=who, how="good" if won else "poor", said=ending, day=day)  # fmt: skip
    by = roll_formula("1d4", random_source=dice).total if won else 1
    moved(session, campaign_id, who, by, f"{one.name} won't forget who was there.")
    if won:
        _learns(session, campaign_id, one)
    award_inspiration(session, campaign_id, f"standing by {one.name} at {tale.place}")
    rule_fact(
        session,
        campaign_id,
        f"{one.name}'s story is told, and settled at {tale.place}: {_short(ending)}",
    )
    award_deeds(session, campaign_id)
    session.commit()
    return ending


def _short(text: str) -> str:
    first = re.split(r"(?<=[.!?”])\s", text)
    kept = ""
    for part in first:
        if kept and len(kept) + len(part) > 180:
            break
        kept = f"{kept} {part}".strip()
    return kept


def _learns(session: Session, campaign_id: int, one: Character) -> None:
    """Training is a reward in the Dungeon Master's Guide: with that weight gone, there's room for something new."""
    from dndllm26.game.feats import COMPANION_ORIGIN, FEATS, _apply, has_feat

    own = COMPANION_ORIGIN.get(one.character_class, "tough")
    key = next((key for key in (own, *LESSONS) if key in FEATS and not has_feat(one, key)), "")
    if not key:
        return
    _apply(one, key)
    session.add(one)
    _tell(session, campaign_id, f"Something has come loose in {one.name}, and there's room for something new: the {FEATS[key].name} feat.")  # fmt: skip


# --- Told and shown -----------------------------------------------------------------------------------


def _mood(bond: Bond, most: int) -> str:
    if bond.loyalty <= 0:
        return "is leaving"
    if bond.loyalty <= 3:
        return "is thinking of the road home"
    if bond.loyalty >= most:
        return "would walk into a fire for you"
    return "would risk life and limb for you" if bond.loyalty >= 10 else "is with you, for now"


def fresh_talk(session: Session, campaign_id: int) -> str:
    """What somebody said by the fire since the storyteller last spoke."""
    for turn in session.exec(
        select(Turn).where(Turn.campaign_id == campaign_id, col(Turn.speaker).in_(["DM", "System"]))
        .order_by(col(Turn.id).desc()).limit(20)
    ).all():  # fmt: skip
        if turn.speaker == "DM":
            return ""
        if ", by the fire: “" in turn.content:
            return turn.content
    return ""


def line_for(session: Session, campaign_id: int) -> str:
    """For the storyteller: what these people carry about with them, as far as it's been told."""
    bonds, most = _fold(session, campaign_id), most_loyal(session, campaign_id)
    said = []
    for one in friends(session, campaign_id):
        bond = bonds.get(one.id or 0)
        if bond is None or not bond.step:
            continue
        tale = BY_KEY[bond.tale]
        if bond.ended:
            last = next(part["text"] for part in bond.story if part.get("end"))
            about = f"their old story is settled ({_short(last)})"
        elif bond.step == 3:
            about = f"has told the party this: “{_short(tale.truth)}” and has asked the hero to come along to {tale.place}. Only the game settles that, there"
        else:
            about = f"has something that they don't talk about, and has said only: “{_short(getattr(tale, STEPS[bond.step - 1]))}” Don't guess at the rest"
        said.append(f"{one.name} {_mood(bond, most)}; {about}.")
    talk = fresh_talk(session, campaign_id)
    if talk:
        said.append(
            f"The party has just rested. This was said: {talk} Open with how it was heard, in two or three sentences, adding no facts to it."
        )
    return " ".join(said)


def settled(session: Session, campaign_id: int) -> list[str]:
    """How the stories ended that were seen through, for the last page."""
    return [
        _short(next(part["text"] for part in bond.story if part.get("end")))
        for bond in _fold(session, campaign_id).values()
        if bond.ended
    ]


def view(session: Session, campaign_id: int) -> list[dict[str, Any]]:
    bonds, most = _fold(session, campaign_id), most_loyal(session, campaign_id)
    hero = next((one for one in _party(session, campaign_id) if one.role == "protagonist"), None)
    shown = []
    for one in friends(session, campaign_id):
        bond = bonds.get(one.id or 0)
        if bond is None:
            continue
        tale = BY_KEY[bond.tale]
        open_ = bond.step == 3 and not bond.ended
        here = open_ and at_the_place(session, campaign_id, tale.place)
        shown.append({
            "id": one.id, "name": one.name, "loyalty": bond.loyalty, "most": most, "mood": _mood(bond, most),
            "title": tale.title if bond.step >= 2 else "", "story": bond.story, "ended": bond.ended,
            "place": tale.place if open_ else "", "here": here,
            "say": f"We go with {one.name} to {tale.place}." if open_ else "",
            "there": tale.there.format(name=first_name(one.name)) if here else "",
            "ways": [
                {
                    "label": way.label.format(name=first_name(one.name)),
                    "how": f"{_price(way.gold, hero.level if hero else 1):,} gp" if way.who == "gold"
                    else f"{first_name(one.name)}'s {way.skill} with your help, DC {way.dc}" if way.who == "companion"
                    else f"Your {way.skill}, DC {way.dc}",
                }
                for way in tale.ways
            ] if here else [],
        })  # fmt: skip
    return shown
