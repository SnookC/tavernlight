"""Portent: a Diviner's d20s, rolled at the end of a long rest and spent on what's to come. Also the
Cosmic Omen a druid of the Stars reads each morning.
"""

from __future__ import annotations

import json
from typing import Any

from dndllm26.db.models import Character
from dndllm26.game.dice import RandomSource, roll_formula
from dndllm26.game.subclasses import subclass_of

PORTENTS = "portents"


def foresee(character: Character, *, dice: RandomSource | None = None) -> str:
    """A new day's visions, on the hero's sheet. Returns a line about them, or ''."""
    path, level = subclass_of(character.resources_json), character.level
    sheet = json.loads(character.resources_json or "{}")
    line = ""
    if path == "divination" and level >= 3:
        seen = [
            roll_formula("1d20", random_source=dice).total for _ in range(3 if level >= 14 else 2)
        ]
        sheet[PORTENTS] = seen
        told = f"{', '.join(map(str, seen[:-1]))} and {seen[-1]}"
        line = f"{character.name} dreams of what's to come: {told} (Portent)."
    if path == "stars" and level >= 6:
        weal = roll_formula("1d6", random_source=dice).total % 2 == 0
        sheet["omen"] = "weal" if weal else "woe"
        line = (
            f"{character.name} reads the stars: {sheet['omen']} "
            f"({'a d6 for friends' if weal else 'a d6 off foes'}, Cosmic Omen)."
        )
    if line:
        character.resources_json = json.dumps(sheet)
    return line


def portents_of(sheet: dict[str, Any]) -> list[int]:
    return [int(value) for value in sheet.get(PORTENTS, [])]


def worst_portent(sheet: dict[str, Any]) -> int | None:
    """The die to spring on a foe."""
    return min(portents_of(sheet), default=None)


def use_portent(sheet: dict[str, Any], value: int) -> bool:
    """Take one of the dice. False if there is none like it."""
    seen = portents_of(sheet)
    if value not in seen:
        return False
    seen.remove(value)
    sheet[PORTENTS] = seen
    return True
