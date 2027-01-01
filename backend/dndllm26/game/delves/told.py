"""The map and the scene agree. A small storyteller, told of a balcony with a very long drop, now and then
tells of a narrow passage with a candle in it, and of a way north that isn't on the map. What the game
knows of the room is put right in the scene: nothing else is touched."""

from __future__ import annotations

import re
from dataclasses import dataclass

_SIDE = re.compile(r"\b(north|south|east|west)(?:ern|ward|wards)?\b(?!-)", re.I)
_A_WAY = re.compile(
    r"\b(?:ways?|passages?|corridors?|doors?|doorways?|stairs?|stairways?|staircase|steps|tunnels?|paths?|"
    r"archways?|arch|halls?|hallways?|gates?|openings?|exits?|leads?|continues?|branch\w*|fork\w*|beckons?|opens?)\b", re.I,
)  # fmt: skip
_SENTENCE = re.compile(r"(?<=[.!?])\s+(?=[A-Z\"“])|(?<=[.!?][\"”])\s+(?=[A-Z\"“])")
_SMALL = frozenset(
    "with that this from into over under very full something somebody isn't than them they their there "
    "where which what when have been like only just still more most every other another".split()
)


@dataclass(frozen=True, slots=True)
class RoomTold:
    name: str  # "the Weather Balcony"
    look: str
    sides: tuple[str, ...]
    fresh: bool  # the party has only just come in, and nobody has told of it yet


def _stems(text: str) -> set[str]:
    return {
        word[:6]
        for word in re.findall(r"[a-z]{4,}", text.casefold().replace("’", "'"))
        if word not in _SMALL
    }


def _ways_that_are(text: str, sides: tuple[str, ...]) -> str:
    """Without the sentences about a way on, when there's none on that side."""
    kept = []
    for paragraph in text.split("\n"):
        lines = []
        for one in _SENTENCE.split(paragraph):
            named = {side.casefold() for side in _SIDE.findall(one)}
            spoken = re.search(r"[\"“”]", one)
            if named and not spoken and _A_WAY.search(one) and not named & set(sides):
                continue
            lines.append(one)
        kept.append(" ".join(lines))
    told = re.sub(r"\n{3,}", "\n\n", "\n".join(kept)).strip()
    return told if len(told) >= max(40, len(text) // 3) else text


def true_to_the_room(text: str, room: RoomTold | None) -> str:
    """The scene, with the room in it that the party is in."""
    if room is None or not text.strip():
        return text
    told = _ways_that_are(text, room.sides)
    if not room.fresh:
        return told
    has = _stems(told)
    name, look = _stems(room.name), _stems(room.look)
    if (name and name <= has) or len(look & has) >= min(2, len(look)):
        return told
    return f"{room.name[:1].upper() + room.name[1:]}: {room.look}.\n\n{told}"
