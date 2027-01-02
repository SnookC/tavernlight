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
    ahead: tuple[
        tuple[str, str, str], ...
    ] = ()  # (side, look, "" or why it's shut) where nobody has been
    chest: str = ""  # while it's shut
    alone: bool = True  # nobody lives here, or nobody does any more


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


_SHUT = r"(?:sealed|barred|blocked|locked|impassable|bricked up|walled up|trapped (?:in|here|inside)|no way (?:out|back)|won't (?:open|budge))"
_WAY_BACK = re.compile(
    r"\b(?:way (?:out|back|in)|exit|entrance|behind you|(?:you (?:came|entered) (?:in )?(?:by|through))|the (?:slot|door|hatch|gate|entry))\b",
    re.I,
)
_SHUT_BEHIND = re.compile(
    rf"(?:,? (?:which|but|and|though|while|as)\b(?:(?! (?:which|but|and|though|while) )[^.!?,])*?\b{_SHUT}\b[^.!?,]*|"
    rf",? (?:blocking|barring|sealing|cutting off) (?:your|the) (?:exit|way|retreat|escape)[^.!?,]*)", re.I,
)  # fmt: skip


def _not_shut_in(text: str) -> str:
    """Nobody is shut in down here unless the map says so, and it never does: the way in is the way out."""
    kept = []
    for paragraph in text.split("\n"):
        lines = []
        for one in _SENTENCE.split(paragraph):
            if (
                re.search(r"[\"“”]", one)
                or not _WAY_BACK.search(one)
                or not re.search(
                    rf"\b{_SHUT}\b|\b(?:blocking|barring|sealing|cutting off) (?:your|the)\b",
                    one,
                    re.I,
                )
            ):
                lines.append(one)
                continue
            less = _SHUT_BEHIND.sub("", one)
            if len(less.split()) > 4 and not re.search(rf"\b{_SHUT}\b", less, re.I):
                lines.append(less if less[-1:] in ".!?" else f"{less.rstrip(' ,')}.")
        kept.append(" ".join(lines))
    told = re.sub(r"\n{3,}", "\n\n", "\n".join(kept)).strip()
    return told if len(told) >= max(40, len(text) // 3) else text


def true_to_the_room(text: str, room: RoomTold | None) -> str:
    """The scene, with the room in it that the party is in."""
    if room is None or not text.strip():
        return text
    told = _ways_that_are(text, room.sides)
    if not any(shut for _side, _look, shut in room.ahead):  # which of them was meant can't be told
        told = _not_shut_in(told)
    if not room.fresh:
        return told
    has = _stems(told)
    name, look = _stems(room.name), _stems(room.look)
    if (name and name <= has) or len(look & has) >= min(2, len(look)):
        return told
    name = re.sub(r"^The ", "the ", room.name)
    return f"This is {name}: {room.look}.\n\n{told}"


def next_moves(room: RoomTold, *, hurt: bool = False) -> list[str]:
    """What there is to do in this very room: nobody wants to hear down here what's cheap today."""
    moves = ["Catch your breath before you go on."] if hurt else []
    if room.chest:
        moves.append(f"Open {room.chest}.")
    for side, look, shut in room.ahead:
        moves.append(
            f"Try to open the way {side}, {look}." if shut else f"Go {side}, through {look}."
        )
    moves.append("Search this room for anything hidden.")
    if not room.ahead:
        moves.append("Go back and try another way.")
    return moves


def goes_somewhere(choice: str, room: RoomTold) -> bool:
    """ "Continue south", from a room without a way south: that's no idea."""
    named = {side.casefold() for side in _SIDE.findall(choice)}
    return not named or bool(named & set(room.sides))
