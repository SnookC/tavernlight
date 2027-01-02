"""“We need a rope!” cries the whole village, and sends the hero to the smith for one, with fifty feet of it in the pack.
A storyteller reads the pack and doesn't think of it. A player who is new to the game doesn't either."""

from __future__ import annotations

from collections.abc import Sequence
import re

from dndllm26.game.goods import CONTENTS
from dndllm26.game.inventory import parse_entry

# What people in stories call for, and what it's called in a pack.
_CALLED_FOR = {
    "rope": r"ropes?", "torch": r"torch(?:es)?|light", "hooded lantern": r"lanterns?|light", "bullseye lantern": r"lanterns?|light", "lamp": r"lamps?|lanterns?|light",
    "crowbar": r"crowbars?|something to pry", "grappling hook": r"grappling hooks?|hooks?", "healer's kit": r"bandages?|healer'?s kit", "healing potion": r"healing potions?|potion of healing|potions?",
    "potion of healing": r"healing potions?|potion of healing|potions?", "rations": r"food|rations?|something to eat", "waterskin": r"water|waterskins?", "blanket": r"blankets?",
    "thieves' tools": r"lockpicks?|thieves'? tools", "holy water": r"holy water", "flask of oil": r"(?:lamp )?oil", "tinderbox": r"tinderbox|fire|flint", "antitoxin": r"antitoxin|antidotes?",
    "ink": r"ink", "parchment": r"parchment|paper", "hammer": r"hammers?", "shovel": r"shovels?|spades?", "manacles": r"manacles|shackles", "ladder": r"ladders?", "bell": r"bells?",
}  # fmt: skip
_NEEDED = r"(?:need|needs|needed|without|if only|fetch|find|bring|get|got|have|has|lend|borrow|look(?:ing)? for|must have|could use|missing|no)"


def _carried(pack: Sequence[str]) -> set[str]:
    have = set()
    for one in pack:
        plain = one.casefold().replace("’", "'")
        parsed = parse_entry(plain)
        have.add(parsed[0] if parsed else plain)
        have |= {inside.casefold() for inside in CONTENTS.get(plain, ())}
    return {re.sub(r"\s*\(\d+\)$", "", one) for one in have}


def called_for(scene: str, pack: Sequence[str]) -> str:
    """What somebody says out loud that they need, and the hero has in the pack: "rope", or ''."""
    have = _carried(pack)
    spoken = " ".join(re.findall(r"[\"“]([^\"“”]*)[\"”]", scene)).replace("’", "'")
    for line in re.split(r"(?<=[.!?])\s+", spoken):
        for thing, names in _CALLED_FOR.items():
            if thing in have and re.search(
                rf"\b{_NEEDED}\b[^.!?]{{0,40}}?\b(?:a|an|some|any|the|more|your|no|without)\s+(?:\w+ ){{0,2}}(?:{names})\b|\b{_NEEDED}\s+(?:{names})\b", line, re.I
            ):  # fmt: skip
                return thing
    return ""


def has_it_line(scene: str, pack: Sequence[str]) -> str:
    """For the storyteller."""
    thing = called_for(scene, pack)
    if not thing:
        return ""
    return (
        f"The hero has {_one_of(thing)} in the pack already, and anybody can see it. Nobody sends them to fetch or buy one, and as soon as the hero "
        "brings it out or says that they have it, it's used."
    )


def _one_of(thing: str) -> str:
    plenty = thing in {"rations", "manacles", "ink", "holy water", "parchment", "thieves' tools"}
    return thing if plenty else f"{'an' if thing[0] in 'aeiou' else 'a'} {thing}"


def bring_it_out(scene: str, pack: Sequence[str]) -> list[str]:
    """ "Take the rope out of your pack." """
    thing = called_for(scene, pack)
    return [f"Take the {thing} out of your pack."] if thing else []
