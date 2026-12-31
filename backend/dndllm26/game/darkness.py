"""Darkness in fights: underground, or outdoors at night, you need darkvision or a light."""

from __future__ import annotations

import re
from collections.abc import Iterable

from dndllm26.game.folk import FOLK

UNDERGROUND = re.compile(
    r"\b(cave|caves|cavern|mine|mines|dungeon|crypt|tomb|catacombs?|sewers?|tunnels?|underdark|"
    r"cellar|barrow|vault|depths)\b",
    re.I,
)
INDOORS = re.compile(
    r"\b(inn|tavern|alehouse|hall|lodge|cottage|house|home|cabin|keep|manor|temple|shrine|chapel|"
    r"church|library|shop|store|tower|castle|palace|abbey|monastery|guild|room|chamber)\b",
    re.I,
)
LIGHT = re.compile(r"\b(torch|torches|lantern|candle|candles|lamp|everburning)\b", re.I)
DARKVISION = frozenset({"drow", *(name.casefold() for name, folk in FOLK.items() if folk.dark)})


def is_dark(location: str, time_of_day: str) -> bool:
    if UNDERGROUND.search(location or ""):
        return True
    return time_of_day == "night" and not INDOORS.search(location or "")


def party_has_light(packs: Iterable[Iterable[str]], sky: Iterable[str] = ()) -> bool:
    """`sky`: what the weather does (open_air.py). Heavy rain and strong wind put out a bare flame."""
    from dndllm26.game.open_air import still_burns

    felt = set(sky)
    return any(
        LIGHT.search(str(item)) and still_burns(str(item), felt) for pack in packs for item in pack
    )


def sees_in_dark(ancestry: str) -> bool:
    return ancestry.casefold() in DARKVISION
