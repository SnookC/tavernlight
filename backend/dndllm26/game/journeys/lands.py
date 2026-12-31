"""How fast the party goes, and through what. The paces are the 2024 Player's Handbook's, the lands the Dungeon
Master's Guide's: what a day is worth in each of them, and how hard it is to find the way and something to eat."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Pace:
    key: str
    name: str
    miles: int  # in a day
    note: str


PACES = (
    Pace("slow", "Slow", 18, "Advantage on finding the way, and on seeing what's coming"),
    Pace("normal", "Normal", 24, "Disadvantage on going unseen"),
    Pace("fast", "Fast", 30, "Disadvantage on finding the way, on seeing what's coming and on going unseen"),
)  # fmt: skip
PACE = {one.key: one for one in PACES}


@dataclass(frozen=True)
class Land:
    key: str
    said: str  # as part of a place's name, so that weather and creatures know where they are
    fastest: str
    way: int  # the DC to keep to it
    food: int  # the DC to find some


LANDS = (
    Land("grassland", "out on the plains", "fast", 5, 15),
    Land("forest", "deep in the forest", "normal", 15, 10),
    Land("hills", "up in the hills", "normal", 10, 15),
    Land("mountains", "high in the mountains", "slow", 15, 20),
    Land("swamp", "in the marshes", "slow", 15, 10),
    Land("coast", "along the wild coast", "normal", 5, 10),
    Land("desert", "in the desert", "normal", 10, 20),
    Land("arctic", "on the frozen tundra", "fast", 10, 20),
)
LAND = {one.key: one for one in LANDS}
_ORDER = ("slow", "normal", "fast")


def allowed(land: str) -> tuple[str, ...]:
    """The paces that the country lets anybody keep."""
    return _ORDER[: _ORDER.index(LAND[land].fastest) + 1]
