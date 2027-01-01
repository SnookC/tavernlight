"""Which moves in an old place need a check, and which: the book has a number for each of them, so nobody has
to be asked, and the answer comes sooner."""

from __future__ import annotations

import re
from typing import Any

from dndllm26.game.catalog import ability_modifier, proficiency_bonus
from dndllm26.game.delves.plan import DC
from dndllm26.game.delves.run import TRIES, opens_it
from dndllm26.game.types import CampaignContext, CharacterSnapshot

_QUIET = re.compile(
    r"\b(?:sneak\w*|creep\w*|quiet\w*|silent\w*|tiptoe\w*|stealth\w*|unseen|unnoticed|hid(?:e|ing))\b",
    re.I,
)
_LOCK = re.compile(r"\b(?:pick\w*|unlock\w*|jimmy|lock ?picks?|thieves' tools)\b", re.I)
_MUSCLE = re.compile(
    r"\b(?:forc\w*|break\w*|bash\w*|kick\w*|shoulder\w*|ram\w*|smash\w*|lever\w*|heave\w*|push\w*|pull\w*|pry|prise)\b",
    re.I,
)
_SEARCH = re.compile(
    r"\b(?:search\w*|look for|feel (?:for|along)|tap\w*|probe\w*|check\w*|examine\w*|inspect\w*|scour\w*)\b[^.!?]{0,60}\b(?:room|walls?|"
    r"floor|place|hall|chamber|hidden|secret|traps?|doors?|passages?|ways?|here|around|everything|everywhere)\b", re.I,
)  # fmt: skip
_BLOWS = re.compile(r"\b(?:attack|strike|stab|shoot|kill|fight|charge|ambush|cast)\w*\b", re.I)


def _bonus(hero: CharacterSnapshot | None, ability: str, skill: str) -> int:
    if hero is None:
        return 0
    trained = {one.casefold() for one in hero.skills}
    more = proficiency_bonus(hero.level) if skill.casefold() in trained else 0
    twice = more if skill in hero.expertise else 0
    return ability_modifier(dict(hero.abilities).get(ability.casefold(), 10)) + more + twice


def _best(hero: CharacterSnapshot | None, *ways: tuple[str, str]) -> tuple[str, str]:
    return max(ways, key=lambda one: _bonus(hero, *one))


def _roll(ability: str, skill: str, reason: str) -> dict[str, Any]:
    return {"requires_roll": True, "ability": ability, "skill": skill, "dc": DC, "reason": reason}


def _side(said: str, shut: tuple[tuple[str, str, str], ...]) -> tuple[str, str, str] | None:
    """The shut way that is meant: named by its side or its look, or the only one there is."""
    for one in shut:
        words = {word for word in re.findall(r"[a-z]{4,}", one[1].casefold())}
        if one[0] in said or len(words & set(re.findall(r"[a-z]{4,}", said))) >= min(2, len(words)):
            return one
    return (
        shut[0]
        if len(shut) == 1 and re.search(r"\b(?:lock|door|gate|grille|hatch|way|it)\b", said)
        else None
    )


def book_of_doors(action: str, context: CampaignContext) -> dict[str, Any] | None:
    """The check that this move asks for in an old place: {} for none at all, None to ask the referee."""
    world = context.world
    if not world.delve:
        return None
    said = re.sub(r"[\"“][^\"”]*[\"”]", " ", action.replace("’", "'")).casefold()
    if _BLOWS.search(said):
        return None
    hero = next((one for one in context.characters if one.role == "protagonist"), None)
    if world.delve_step in {"moved", "entered", "left"}:
        return None if _QUIET.search(said) else {}
    room = world.delve_room
    if room is not None and room.chest and room.alone and opens_it(action, room.chest):
        return {}  # nobody's looking, and it has no lock: then it's a lid
    way = _side(said, world.delve_shut) if TRIES.search(said) else None
    if way is not None:
        side, look, kind = way
        by_hand, by_force = ("Dexterity", "Sleight of Hand"), ("Strength", "Athletics")
        if kind != "locked" or (_MUSCLE.search(said) and not _LOCK.search(said)):
            ability, skill = by_force
        elif _LOCK.search(said):
            ability, skill = by_hand
        else:
            ability, skill = _best(hero, by_hand, by_force)
        how = "Picking the lock" if skill == "Sleight of Hand" else "Forcing"
        return _roll(
            ability,
            skill,
            f"{how} of {look}, {side}." if how.startswith("P") else f"{how} {look}, {side}.",
        )
    if _SEARCH.search(said) and not re.search(
        r"\b(?:chest|coffer|body|bodies|corpse|strongbox)\b", said
    ):
        if world.delve_searched:
            return {}
        ability, skill = _best(hero, ("Intelligence", "Investigation"), ("Wisdom", "Perception"))
        return _roll(ability, skill, "Finding what somebody took care to hide.")
    return {} if world.delve_step == "shut" else None
