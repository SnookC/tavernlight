"""Other ways of telling, for the rehearsals to try. Each changes how the storyteller works, and not what it's told:
after two long nights and sixty of them, one-sentence lessons had taught it nothing that could be proved."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

WAY = "way"  # what a lesson of this kind is called in the book
NAME = "How it tells"


@dataclass(frozen=True, slots=True)
class Way:
    text: str  # for the player
    change: dict[str, Any]
    goes_on: bool = False  # only for a storyteller that can go on from half a scene


WAYS = (
    Way("It looks at every sentence before you see it, and takes back the ones that are wrong.", {"watch": True}, goes_on=True),
    Way("It tells more calmly, with fewer surprises.", {"warmth": 0.8}),
    Way("It reads only the last few scenes again before each new one.", {"memory": 4500}),
    Way("It tells very calmly, and keeps to what's there.", {"warmth": 0.6}),
    Way("It reads only the last scene or two again before each new one.", {"memory": 2200}),
    Way("It tells more freely, with more surprises.", {"warmth": 1.2}),
)  # fmt: skip
