"""Somebody who knows the game. The others leave after fourteen moves; a regular takes a job for pay, sees it through and
goes back for the money, and along the way comes everything that nobody meets in the first hour."""

from __future__ import annotations

import random
import re
from typing import Any

from dndllm26.game.combat import _enemy_template, _monster_target
from dndllm26.game.places import at_the_spot, head_of
from dndllm26.llm.client import ModelService
from dndllm26.rehearsal.books import hero_of
from dndllm26.rehearsal.player import Persona, Player

_NOT_THEM = frozenset(
    ("commoner", "guard", "noble", "priest")
)  # the cook isn't what makes the kitchen dangerous
LONG = 45  # moves
EVERY = 4  # every fourth evening is theirs, and the second one of a night
LEVELS = (1, 1, 2, 3, 4, 5)
TRIES = 4  # on the way to one place

REGULAR = Persona(
    "regular",
    "You know the game well, and you've taken a job for pay. You do what the job needs: you look for what's asked, you question whoever may know, "
    "you deal with whoever is in the way, and you don't start anything else.",
    r"^(?:go to|search|look for|take|tell|bring|hand|open|follow|listen|ask|press on|go on|fight)",
    0.35,
    ("I search this place from end to end.", "I ask whoever is here what happened.", "I go on.", "I follow the tracks."),
)  # fmt: skip


class Regular(Player):
    def __init__(self, models: ModelService, chance: random.Random) -> None:
        super().__init__(REGULAR, models, chance)
        self.tries = 0  # to get to the same place
        self.here = 0  # moves at the place of a job
        self.lost = ""  # a place that couldn't be reached
        self._rested = -99
        self._moves = 0

    # --- With the buttons -------------------------------------------------------------------------------

    def button(self, detail: dict[str, Any]) -> tuple[str, dict[str, Any]] | None:
        """What's done on the screen before the next move: a job taken, or a rest when it's needed."""
        self._moves += 1
        jobs, hero = detail.get("jobs") or {}, hero_of(detail)
        if not (jobs.get("taken") or jobs.get("owed")) and jobs.get("in_town") and jobs.get("offers"):  # fmt: skip
            return "jobs/take", {"job": self._chance.choice(jobs["offers"])["key"]}
        hp, most = int(hero.get("current_hp") or 0), int(hero.get("max_hp") or 1)
        if 0 < hp * 2 < most and self._moves - self._rested > 8:
            self._rested = self._moves
            return "rest", {"kind": "short", "hit_dice": 2}
        return None

    # --- And with words ---------------------------------------------------------------------------------

    def errand(self, detail: dict[str, Any], place: str, scene: str = "") -> str:
        """The next move when the job itself says what it is, or ''."""
        jobs = detail.get("jobs") or {}
        if owed := jobs.get("owed"):
            self.tries += 1
            who = owed[0]["who"]
            return (
                f"I go back to {who} and tell them that it's done."
                if self.tries % 3
                else f"I ask {who} for my pay: {owed[0]['pay']} gold, as agreed."
            )
        if taken := jobs.get("taken"):
            if has := taken[0].get("has"):
                self.tries += 1
                return f"I go back to {taken[0]['who']} and bring them the {has}."
            spot = re.sub(r"^an? ", "the ", str(taken[0]["spot"]))
            if not self.is_there(detail, place, scene):
                self.tries += 1
                if self.tries > TRIES:
                    self.lost = spot
                return f"I go to {spot}."
            self.here += 1
            # What guards the place won't go away by itself, and somebody has to find out how the game fights.
            if (
                self.here % 5 == 4
                and (foe := _monster_target(re.sub(r"[\"“][^\"“”]*[\"”]", " ", scene))[0])
                and _enemy_template(foe) not in _NOT_THEM
            ):
                return f"I attack the {foe.casefold()}!"
        self.tries = 0
        return ""

    @staticmethod
    def is_there(detail: dict[str, Any], place: str, scene: str = "") -> bool:
        taken = (detail.get("jobs") or {}).get("taken") or []
        if not taken:
            return False
        spot = str(taken[0]["spot"])
        told = re.sub(r"[\"“][^\"“”]*[\"”]", " ", scene)
        return bool(place) and at_the_spot(spot, place) or bool(re.search(rf"\b{re.escape(head_of(spot))}\b", told, re.I))  # fmt: skip

    async def next(self, detail: dict[str, Any], place: str, scene: str, choices: list[str]) -> str:
        if self.tries <= TRIES + 2 and (move := self.errand(detail, place, scene)):
            return move
        about = ""
        for job in (detail.get("jobs") or {}).get("taken") or []:
            about = next(
                (str(one.get("objective") or "") for one in detail.get("quests") or [] if one.get("title") == job["title"]), ""
            )  # fmt: skip
        useful = [one for one in choices if re.search(self.persona.likes, one, re.I)]
        return await self.move(f"{scene}\n\nYour job: {about}" if about else scene, useful or choices)  # fmt: skip
