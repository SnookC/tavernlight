"""The books of an evening. What the story says and what the game has written down are two things, and a player finds out
about the difference when they want to pay with coins that they've only been told of."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
import json
import re
from typing import Any

from dndllm26.game.coins import _WILL_PAY, numbers_in
from dndllm26.game.inventory import COIN_VALUES, parse_entry

_TO_THE_HERO = re.compile(
    r"\b(?:count(?:s|ing)?|hand(?:s|ing)?|press(?:es|ing)?|slid(?:es|ing)|drop(?:s|ping)?|giv(?:es|ing)|toss(?:es|ing)?|pass(?:es|ing)?|push(?:es|ing)?)\b"
    r"[^.!?]{0,80}\b(?:you|your)\b|\byou (?:\w+ly )?(?:pocket|take|find|collect|receive|gain)\b",
    re.I,
)
_ONLY_TALK = re.compile(
    r"\b(?:promis\w*|worth|reward of|prices?|costs?|owes?|would|could|if|offer\w*|bet|asks? for)\b",
    re.I,
)
_NOT_YET = re.compile(
    r"stay here until then|are in the purse already|hasn't got|no coin has changed hands", re.I
)
_GOLD = re.compile(r"(?P<sum>(?:[\w,’'-]+\s+){1,4}?)(?:gold|gp)\b", re.I)


def hero_of(detail: dict[str, Any]) -> dict[str, Any]:
    return next(
        (one for one in detail.get("characters") or [] if one.get("role") == "protagonist"), {}
    )


def purse(detail: dict[str, Any]) -> int:
    """In copper pieces."""
    found = [parse_entry(str(one)) for one in json.loads(hero_of(detail).get("inventory_json") or "[]")]  # fmt: skip
    return sum(COIN_VALUES[one[0]] * one[1] for one in found if one and one[0] in COIN_VALUES)


# “Inside, you find a small pouch containing 80 gp”: that lies there until the player takes it.
_LIES_THERE = re.compile(
    r"\byou (?:\w+ly )?(?:find|see|spot|discover|notice|uncover|reveal)\b[^.!?]*\b(?:containing|contains|holding|full of|filled with|inside)\b|"
    r"\b(?:inside|within|in it),? (?:you (?:\w+ly )?(?:find|see|spot|discover|notice)|there (?:is|are)|lies?)\b", re.I,
)  # fmt: skip
_TAKES = re.compile(r"\b(?:take|pocket|gather|scoop|grab|stow|tuck|collect|slip)\b", re.I)


def told_of(scene: str) -> int:
    """How much gold this scene puts into the hero's hand, in so many words."""
    best = 0
    for line in re.split(r"(?<=[.!?])[\"”]?\s+", scene):
        bare = re.sub(r"[\"“][^\"”]*[\"”]", " ", line)
        if (
            not _TO_THE_HERO.search(bare)
            or _WILL_PAY.search(line)
            or _ONLY_TALK.search(bare)
            or (_LIES_THERE.search(bare) and not _TAKES.search(bare))
        ):
            continue
        for found in _GOLD.finditer(line):
            best = max(best, *numbers_in(found["sum"]), 0)
    return best


@dataclass(slots=True)
class Books:
    """What's looked at after every move. Each thing is found once in an evening."""

    found: set[str] = field(default_factory=set)
    taken: dict[str, int] = field(default_factory=dict)  # jobs in hand, and how long
    there: dict[str, int] = field(default_factory=dict)  # moves at the place of each
    done: list[tuple[str, int]] = field(default_factory=list)
    failed: list[str] = field(default_factory=list)

    def look(
        self,
        before: dict[str, Any],
        after: dict[str, Any],
        scenes: Sequence[str],
        notes: Sequence[str] = (),
    ) -> list[tuple[str, str]]:
        """What doesn't agree: (what it is, what was told)."""
        wrong: list[tuple[str, str]] = []
        hero = hero_of(after)
        hp, most = int(hero.get("current_hp") or 0), int(hero.get("max_hp") or 0)
        if hero and not 0 <= hp <= most:
            wrong.append(("Hit points that can't be", f"{hp} of {most}"))
        had, has = purse(before), purse(after)
        gold = max((told_of(one) for one in scenes), default=0)
        if any(_NOT_YET.search(one) for one in notes):
            gold = 0  # the game has said so itself: they pay when it's done
        if gold and has - had < gold * 100 * 0.9:
            story = " ".join(" ".join(scenes).split())
            wrong.append(
                (
                    "Gold in the story that never got into the purse",
                    f"Told of: {gold} gp. The purse went from {had / 100:g} to {has / 100:g} gp.\n{story}",
                )
            )
        fresh = [one for one in wrong if one[0] not in self.found]
        self.found |= {one[0] for one in fresh}
        return fresh

    def jobs(self, detail: dict[str, Any], *, there: bool) -> None:
        """Count the moves of every job in hand, and see which one has been paid."""
        jobs = detail.get("jobs") or {}
        open_ = [str(one["title"]) for key in ("taken", "owed") for one in jobs.get(key) or []]
        lost = {str(one["title"]) for one in detail.get("quests") or [] if one.get("status") in {"failed", "abandoned"}}  # fmt: skip
        for title in list(self.taken):
            if title in lost:
                self.failed.append(title)
                del self.taken[title]
            elif title not in open_:
                self.done.append((title, self.taken.pop(title)))
        for title in open_:
            self.taken[title] = self.taken.get(title, 0) + 1
            if there:
                self.there[title] = self.there.get(title, 0) + 1
