"""What a path leaves the player to choose: a Battle Master's maneuvers, a Hunter's prey.

Nobody is stuck with a choice to make: places left open are filled with a sensible pick. Choices
sit on the sheet under PICKS. A Hunter may change theirs between fights; a maneuver given up for
another takes one of the swaps that come with learning new ones.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from sqlmodel import Session

from dndllm26.core.errors import ConflictError, ValidationError
from dndllm26.db.models import Character
from dndllm26.game.path_moves import MANEUVERS
from dndllm26.game.path_pools import pools_of
from dndllm26.game.paths import path_of

PICKS = "path_picks"
SWAPS = "path_swaps"
NEW_MANEUVERS = (7, 10, 15)


@dataclass(frozen=True)
class Choice:
    path: str
    level: int
    label: str
    note: str
    options: dict[str, tuple[str, str]]  # key: (name, what it does), the first ones by default
    count: Callable[[int], int] = lambda _level: 1
    free: bool = True  # may be changed whenever there's no fight on


def _maneuvers_known(level: int) -> int:
    return 3 + 2 * sum(level >= at for at in NEW_MANEUVERS)


_FIRST = ("precision_attack", "trip_attack", "riposte", "menacing_attack", "parry",
          "feinting_attack", "rally", "goading_attack", "pushing_attack")  # fmt: skip
CHOICES: dict[str, Choice] = {
    "maneuvers": Choice(
        "battle_master", 3, "Maneuvers", "What you can spend superiority dice on.",
        {key: MANEUVERS[key] for key in sorted(
            MANEUVERS, key=lambda key: _FIRST.index(key) if key in _FIRST else len(_FIRST))},
        _maneuvers_known, free=False,
    ),
    "prey": Choice(
        "hunter", 3, "Hunter's Prey", "Change it between fights whenever you like.",
        {
            "colossus_slayer": ("Colossus Slayer", "Once a turn 1d8 more to a foe that's already "
                                "hurt"),
            "horde_breaker": ("Horde Breaker", "Once a turn a second swing, at another foe"),
        },
    ),
    "tactics": Choice(
        "hunter", 7, "Defensive Tactics", "Change it between fights whenever you like.",
        {
            "multiattack_defense": ("Multiattack Defense", "A foe that hits you has disadvantage "
                                    "on its other attacks that turn"),
            "escape_the_horde": ("Escape the Horde", "Parting swings at you have disadvantage"),
        },
    ),
    "beast": Choice(
        "beast_master", 3, "Your beast", "Change it between fights whenever you like.",
        {
            "beast_of_the_land": ("Beast of the Land", "A wolf or the like: tougher, hits harder, "
                                  "and its first strike in a fight can knock a foe down"),
            "beast_of_the_sky": ("Beast of the Sky", "A hawk or the like: it strikes the back "
                                 "lane too"),
        },
    ),
}  # fmt: skip


def _sheet(character: Character) -> dict[str, Any]:
    return json.loads(character.resources_json or "{}")


def _open(character: Character, sheet: dict[str, Any]) -> dict[str, Choice]:
    return {
        key: choice
        for key, choice in CHOICES.items()
        if choice.path == sheet.get("subclass") and character.level >= choice.level
    }


def picks(character: Character, key: str) -> list[str]:
    """What this hero has chosen, open places filled with the usual picks."""
    sheet = _sheet(character)
    choice = _open(character, sheet).get(key)
    if choice is None:
        return []
    chosen = [one for one in sheet.get(PICKS, {}).get(key, []) if one in choice.options]
    rest = [one for one in choice.options if one not in chosen]
    return [*chosen, *rest][: choice.count(character.level)]


def picked(character: Character, one: str) -> bool:
    return any(one in picks(character, key) for key in CHOICES)


def learn(character: Character, old_level: int, new_level: int) -> None:
    """New maneuvers bring the chance to swap an old one."""
    sheet = _sheet(character)
    if sheet.get("subclass") != "battle_master":
        return
    if fresh := sum(old_level < at <= new_level for at in NEW_MANEUVERS):
        sheet[SWAPS] = int(sheet.get(SWAPS, 0)) + fresh
        character.resources_json = json.dumps(sheet)


def choose(
    session: Session, campaign_id: int, character_id: int, key: str, wanted: list[str]
) -> Character:
    from dndllm26.game.combat import active_encounter

    character = session.get(Character, character_id)
    if character is None or character.campaign_id != campaign_id:
        raise ConflictError("That hero is not in this campaign.")
    sheet = _sheet(character)
    choice = _open(character, sheet).get(key)
    if choice is None:
        raise ConflictError(f"{character.name} has no such choice to make.")
    if active_encounter(session, campaign_id):
        raise ConflictError("Choose between fights.")
    wanted = list(dict.fromkeys(wanted))
    if unknown := [one for one in wanted if one not in choice.options]:
        raise ValidationError(f"{unknown[0]} isn't one of the choices.")
    if len(wanted) > choice.count(character.level):
        raise ValidationError(f"{character.name} can have {choice.count(character.level)}.")
    before = sheet.get(PICKS, {}).get(key, [])
    lost = len([one for one in before if one not in wanted])
    if lost and not choice.free:
        swaps = int(sheet.get(SWAPS, 0))
        if lost > swaps:
            raise ConflictError("A maneuver can be swapped at levels 7, 10 and 15.")
        sheet[SWAPS] = swaps - lost
    sheet[PICKS] = {**sheet.get(PICKS, {}), key: wanted}
    character.resources_json = json.dumps(sheet)
    session.add(character)
    session.commit()
    session.refresh(character)
    return character


def path_card(character: Character) -> dict[str, Any] | None:
    """The hero's path for the Party sheet: what it gives, what's to come, what's left today."""
    from dndllm26.game.allies import beast_hp

    sheet = _sheet(character)
    path = path_of(sheet.get("subclass"))
    if path is None:
        return None
    return {
        "name": path.name,
        "summary": path.summary,
        "features": [
            {"level": level, "name": name, "text": text, "reached": level <= character.level}
            for level, name, text in path.features
        ],
        "pools": [
            *pools_of(character, sheet),
            *(
                [{"name": "Your beast's HP", "left": beast[0], "most": beast[1]}]
                if (beast := beast_hp(character))
                else []
            ),
        ],
        "choices": [
            {
                "key": key,
                "label": choice.label,
                "note": choice.note,
                "count": choice.count(character.level),
                "options": [
                    {"key": one, "name": name, "text": text}
                    for one, (name, text) in choice.options.items()
                ],
                "chosen": picks(character, key),
                "fixed": []
                if choice.free or int(sheet.get(SWAPS, 0)) > 0
                else [one for one in sheet.get(PICKS, {}).get(key, []) if one in choice.options],
            }
            for key, choice in _open(character, sheet).items()
        ],
    }
