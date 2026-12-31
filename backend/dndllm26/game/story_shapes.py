"""Polymorph, True Polymorph, Shapechange and Animal Shapes between fights: "I cast Polymorph on Brom and
turn him into a giant eagle." In fights they are borrowed.py.
"""

from __future__ import annotations

import json
import re
from collections.abc import Sequence
from typing import Any

from sqlalchemy.orm import object_session
from sqlmodel import Session

from dndllm26.core.errors import ConflictError
from dndllm26.db.models import Character
from dndllm26.game.beasts import SEEN, shape_named
from dndllm26.game.borrowed import FROM_PARENT, a, creatures_seen
from dndllm26.game.challenge import CHALLENGE
from dndllm26.game.elixirs import TEMP_HP
from dndllm26.game.story_spells import EVERY_SPELL
from dndllm26.game.wild_shape import STORY, _which, no_beast

LENDS = frozenset(FROM_PARENT)
ANY_CREATURE = frozenset({"true_polymorph", "shapechange"})
NO = "no:"  # before the reason why it can't be done
_BY_ALL = 4  # Animal Shapes: beasts up to this challenge

_INTO = re.compile(
    r"\b(?:in ?to|to be(?:come)?|becomes?|as|shape of|form of)\b(?P<what>.*)", re.I | re.S
)
_ELSE = re.compile(
    r"^\W*(?:up)?on (?!my\b|me\b|us\b)\w|\b(?:him|her|them|it)\b(?: \w+)? into\b|"
    r"\b(?:the|that|this|an?|every|both) (?:[\w'-]+ ){1,3}(?:in ?to|becomes?)\b", re.I,
)  # fmt: skip


def shape_asked(session: Session, campaign_id: int, key: str, rest: str) -> str:
    """The shape some words ask for, or ""."""
    found = _INTO.search(rest)
    said = found["what"] if found else rest
    if key in ANY_CREATURE:
        words = said.casefold()
        named = [
            (words.find(shape.name.casefold()), -len(shape.name), one)
            for one in creatures_seen(session, campaign_id)
            if one in CHALLENGE and (shape := shape_named(f"{SEEN}{one}")).name.casefold() in words
        ]
        if named:
            return f"{SEEN}{min(named)[2]}"
    if key not in ANY_CREATURE and (why := no_beast(said)):
        return f"{NO}{why[0].upper()}{why[1:]}, and {EVERY_SPELL[key].name} makes beasts only."
    shape = _which(said) or (_which(said.partition(" a ")[2]) if " a " in said else "")
    if not shape and found and re.match(r"\s*(?:an?|the)\s+\w", said):
        most = "a creature they have seen" if key in ANY_CREATURE else "a beast"
        return f"{NO}{EVERY_SPELL[key].name} needs {most} to go by, and that isn't one."
    return shape


def whom(
    key: str, caster: Character, party: Sequence[Character], named: Character | None, rest: str
) -> list[Character]:
    """Who is to be changed, or [] when it's somebody outside the party."""
    if key == "shapechange":
        return [caster]
    if key == "animal_shapes":
        return [one for one in party if one.current_hp > 0]
    if named is not None:
        return [named]
    return [] if _ELSE.search(rest) else [caster]


def put_on(cast: Any) -> None:
    """The shape is on. Too mighty a one is refused, and then nothing has been spent."""
    if cast.shape.startswith(NO):
        raise ConflictError(cast.shape.removeprefix(NO))
    form = shape_named(cast.shape)
    for one in cast.on:
        most = _BY_ALL if cast.key == "animal_shapes" else one.level
        if form.challenge > most:
            raise ConflictError(
                f"{a(form.name).capitalize()} is too much for {one.name}: {cast.spell.name} goes up to challenge "
                f"{most} for them."
            )
        sheet = json.loads(one.resources_json or "{}")
        sheet[STORY] = {
            "form": cast.shape, "spans": 5 if cast.key == "animal_shapes" else 1,
            "by": cast.caster.id, "spell": cast.key,
        }  # fmt: skip
        sheet[TEMP_HP] = max(int(sheet.get(TEMP_HP, 0) or 0), form.hp)
        one.resources_json = json.dumps(sheet)
        cast.lines.append(f"{one.name} becomes {a(form.name)}, with {form.hp} temporary HP.")
    cast.choice = form.name


def worn(sheet: dict[str, Any]) -> dict[str, Any] | None:
    """The shape a spell has lent, from somebody's sheet, or None."""
    held = sheet.get(STORY)
    return held if isinstance(held, dict) and held.get("by") else None


def ends_for(caster: Character, people: Sequence[int]) -> None:
    """The caster has let go: everybody is themselves again."""
    session = object_session(caster)
    for number in people if session is not None else ():
        one = session.get(Character, number)  # type: ignore[union-attr]
        sheet = json.loads(one.resources_json or "{}") if one else {}
        held = worn(sheet)
        if one is None or held is None or held["by"] != caster.id:
            continue
        sheet.pop(STORY)
        sheet.pop(TEMP_HP, None)
        one.resources_json = json.dumps(sheet)
        session.add(one)  # type: ignore[union-attr]


def slips_off(character: Character, sheet: dict[str, Any], held: dict[str, Any]) -> None:
    """One of them has had enough of it: the spell has nothing left to hold, unless it's on others too."""
    from dndllm26.game.story_magic import AT_WORK

    def without(entries: list[dict[str, Any]]) -> list[dict[str, Any]]:
        kept = []
        for entry in entries:
            if entry.get("key") == held.get("spell"):
                entry = {**entry, "on": [one for one in entry["on"] if one != character.id]}
                if not entry["on"]:
                    continue
            kept.append(entry)
        return kept

    sheet.pop(TEMP_HP, None)
    if held["by"] == character.id:
        sheet[AT_WORK] = without(sheet.get(AT_WORK, []))
        return
    session = object_session(character)
    caster = session.get(Character, held["by"]) if session is not None else None
    if caster is not None:
        theirs = json.loads(caster.resources_json or "{}")
        theirs[AT_WORK] = without(theirs.get(AT_WORK, []))
        caster.resources_json = json.dumps(theirs)
        session.add(caster)  # type: ignore[union-attr]


def lent_line(character: Character, held: dict[str, Any]) -> str:
    """For the GM: somebody is something else by a spell, and what that means."""
    form = shape_named(str(held["form"]))
    keeps = held.get("spell") == "shapechange"
    talk = (
        "Their mind, their voice and their spells are their own."
        if keeps
        else "Their mind is their own, but they CAN'T SPEAK and can't cast spells: only the sounds and signs such "
        "a creature can make."
    )
    return (
        f"{character.name} IS {a(form.name).upper()} right now ({EVERY_SPELL[str(held['spell'])].name}, held for up "
        f"to an hour), and looks it to everybody. {form.moves}. What such a creature does by nature (climb, fly, "
        f"squeeze through, carry a rider) simply works. {talk} Clothes and gear are part of the shape."
    )
