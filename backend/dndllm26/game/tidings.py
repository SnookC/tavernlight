"""What has reached the hero since the last scene: a letter, a payment, somebody who has come for their money.

The game settles these things between two scenes, and says so in a line of its own. A Game Master who isn't
told of them goes on as if nothing had happened: Durra paid back 2,100 gp once, and said, "How can I
assist you today?" """

from __future__ import annotations

import re
from collections.abc import Sequence
from typing import Any

MOST, LETTERS = 3, 420
_NEWS = re.compile(
    r"^(?:A letter from|A message from|The Pell sisters|Word from|News from|Trouble at)\b|"
    r"\b(?:takings from|comes? for (?:their|his|her|the|your) .{0,120}\b(?:money|gold|coin|gp)\b|pays? you back|paid you back|"
    r"your share of|breaks out in|is rid of|is over cackle fever|is blind again|wings over|"
    r"has fallen due|falls due|sends for you|has been robbed)\b", re.I,
)  # fmt: skip
_DICE = re.compile(r"\s*\((?:d20|1d20|Constitution save)[^)]*\)", re.I)


def since_the_last_scene(turns: Sequence[Any]) -> list[str]:
    """The game's own lines after the last thing the GM told, news only, oldest first."""
    fresh: list[str] = []
    for turn in reversed(turns):
        if turn.speaker == "DM":
            break
        if turn.speaker == "System" and _NEWS.search(turn.content):
            fresh.append(" ".join(_DICE.sub("", turn.content).split()))
    return fresh[:MOST][::-1]


def tidings_line(turns: Sequence[Any]) -> str:
    """For the GM's list of what this scene has to do, or ""."""
    news = since_the_last_scene(turns)
    if not news:
        return ""
    return (
        "This has reached the hero since the last scene, and the game has settled it already. Show it in a "
        "sentence or two: who brings it or sends it, with the exact sums, and nothing added or taken away: "
        + " ".join(news)[:LETTERS]
    )


def stays_here(action: str, place: str) -> str:
    """A small model likes to walk the hero off to somewhere it has thought of."""
    from dndllm26.game.traders import moves_on

    if not place or moves_on(action):
        return ""
    return f"The scene stays where it is, at {place}: nobody carries the hero off to another place."
