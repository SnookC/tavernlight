"""Which languages a hero speaks, reads and writes (2024 rules): Common, two more from the standard list,
and what a class brings: a rogue's cant, a druid's secret tongue, a ranger's years on the road.

The player chooses on the Party sheet; companions come with theirs. The storyteller is told whether a
tongue the player reaches for is one they know, so that runes nobody can read stay shut."""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Sequence

from sqlmodel import Session

from dndllm26.core.errors import ConflictError, NotFoundError, ValidationError
from dndllm26.db.models import Character

KEY = "languages"
STANDARD = (
    "Common", "Common Sign Language", "Draconic", "Dwarvish", "Elvish", "Giant", "Gnomish", "Goblin", "Halfling",
    "Orc",
)  # fmt: skip
RARE = (
    "Abyssal", "Celestial", "Deep Speech", "Druidic", "Infernal", "Primordial", "Sylvan", "Thieves' Cant",
    "Undercommon",
)  # fmt: skip
_ALL = {one.casefold(): one for one in (*STANDARD, *RARE)}
_OF_FOLK = {
    "aasimar": "Celestial", "dragonborn": "Draconic", "dwarf": "Dwarvish", "elf": "Elvish", "half-elf": "Elvish",
    "gnome": "Gnomish", "goliath": "Giant", "halfling": "Halfling", "orc": "Orc", "half-orc": "Orc",
    "tiefling": "Infernal", "drow": "Undercommon",
}  # fmt: skip


def _picked(character: Character) -> list[str]:
    return [str(one) for one in json.loads(character.resources_json or "{}").get(KEY, [])]


def _from_class(character: Character) -> list[str]:
    return {"Rogue": ["Thieves' Cant"], "Druid": ["Druidic"]}.get(character.character_class, [])


def _of_any_kind(character: Character) -> int:
    """How many may come from the rare list too: Thieves' Cant brings one more, Deft Explorer two."""
    if character.character_class == "Rogue":
        return 1
    return 2 if character.character_class == "Ranger" and character.level >= 2 else 0


def _brought_along(character: Character) -> list[str]:
    """A companion's own: their folk's tongue first, then whatever their life gave them."""
    own = _OF_FOLK.get((character.ancestry or "").casefold())
    seed = hashlib.sha256(f"{character.name}|{character.character_class}".encode()).digest()
    others = [one for one in STANDARD[1:] if one != own]
    others.sort(key=lambda one: hashlib.sha256(seed + one.encode()).digest())
    return [*([own] if own else []), *others][: 2 + _of_any_kind(character)]


def known(character: Character) -> list[str]:
    picked = _picked(character)
    if character.role != "protagonist" and not picked:
        picked = _brought_along(character)
    return list(dict.fromkeys(["Common", *_from_class(character), *picked]))


def card(character: Character) -> dict[str, object]:
    """What the Party sheet shows: the languages known, and the choices still open."""
    if character.role != "protagonist":
        return {"known": known(character), "left": 0, "from": []}
    picked, extra = _picked(character), _of_any_kind(character)
    left = max(0, 2 + extra - len(picked))
    rare_left = extra - sum(one in RARE for one in picked)
    offered = [*STANDARD, *(RARE if rare_left > 0 else ())]
    have = known(character)
    return {
        "known": have, "left": left, "from": [one for one in offered if one not in have] if left else [],
    }  # fmt: skip


def choose(session: Session, campaign_id: int, character_id: int, language: str) -> Character:
    character = session.get(Character, character_id)
    if character is None or character.campaign_id != campaign_id:
        raise NotFoundError("Nobody like that is in this campaign.")
    name = _ALL.get(" ".join(language.replace("’", "'").split()).casefold())
    if name is None:
        raise ValidationError("There is no such language.")
    sheet = card(character)
    if name in known(character):
        raise ConflictError(f"{character.name} knows {name} already.")
    if not sheet["left"]:
        raise ConflictError(f"{character.name} has no language left to choose.")
    if name not in sheet["from"]:
        raise ConflictError(f"{name} is a rare language, and nobody picks that up by the way.")
    resources = json.loads(character.resources_json or "{}")
    resources[KEY] = [*_picked(character), name]
    character.resources_json = json.dumps(resources)
    session.add(character)
    session.commit()
    session.refresh(character)
    return character


_SPELT = {
    "elven": "Elvish", "dwarven": "Dwarvish", "orcish": "Orc", "giantish": "Giant", "sign language": "Common Sign Language",
    "thieves cant": "Thieves' Cant", "demonic": "Abyssal", "gnomic": "Gnomish", "goblinoid": "Goblin",
    **{one.casefold(): one for one in (*STANDARD, *RARE) if one != "Common"},
}  # fmt: skip
_NAME = "|".join(sorted((re.escape(one) for one in _SPELT), key=len, reverse=True))
_SPOKEN = re.compile(
    rf"\b(?:in|speak(?:s|ing)?|know|understand|read|write|using|use) (?:(?:my|some|their|his|her|broken|fluent|perfect|"
    rf"bad|halting) )*(?P<name>{_NAME})\b"
    r"(?=\s*(?:$|[.,;:!?\"”)]|and\b|to\b|with\b|where\b|what\b|who\b|why\b|how\b|that\b|if\b|whether\b|for\b|about\b|"
    r"when\b|because\b|so\b|on\b|as\b|but\b|language\b|tongue\b))", re.I,
)  # fmt: skip
_WRITTEN = re.compile(
    rf"\b(?P<name>{_NAME}) (?:runes?|script|writing|letters?|inscriptions?|words?|text|tongue|language|characters|"
    r"glyphs?|signs|verses?|scroll|book|poem|song)\b", re.I,
)  # fmt: skip
_BY_MAGIC = re.compile(r"\b(?:comprehend languages|tongues)\b", re.I)


def tongue_line(
    action: str, party: Sequence[tuple[str, Sequence[str], int]], at_work: Sequence[str] = ()
) -> str:
    """What the storyteller should know when the player reaches for a language. `party`: (name, languages,
    how many they have still to choose), the hero first."""
    if not party or not (found := _SPOKEN.search(action) or _WRITTEN.search(action)):
        return ""
    tongue = _SPELT[found["name"].casefold().replace("’", "'")]
    hero, languages, left = party[0]
    if tongue in languages:
        return f"{hero} knows {tongue}, to speak and to read: give what is said or written in plain words."
    if any(_BY_MAGIC.search(one) for one in at_work):
        return f"By magic {hero} understands {tongue} for now: give what is said or written in plain words."
    if left:
        return ""  # it may yet turn out to be one of theirs
    for name, theirs, _open in party[1:]:
        if tongue in theirs:
            return (
                f"{hero} doesn't know {tongue}, but {name} knows {tongue} and puts it into Common."
            )
    return (
        f"{hero} doesn't know {tongue}. Tell what it sounds or looks like, never what it means, and whoever is "
        f"spoken to in it hears a word or two mangled. A friend who knows it, a scholar or magic could help."
    )
