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
from dndllm26.game.spells import SPELLS

PICKS = "path_picks"
SWAPS = "path_swaps"
NEW_MANEUVERS = (7, 10, 15)
Options = dict[str, tuple[str, str]]  # key: (name, what it does), the first ones by default
FREELY = "Change it between fights whenever you like."


@dataclass(frozen=True)
class Choice:
    path: str  # the path that offers it, or the class
    level: int
    label: str
    note: str
    options: Options | Callable[[Character], Options]
    count: Callable[[int], int] = lambda _level: 1
    free: bool = True  # may be changed whenever there's no fight on
    swaps: str = ""  # otherwise: when one may be given up for another

    def open_to(self, character: Character) -> Options:
        return self.options(character) if callable(self.options) else self.options


def _maneuvers_known(level: int) -> int:
    return 3 + 2 * sum(level >= at for at in NEW_MANEUVERS)


def _discoveries(character: Character) -> Options:
    """Magical Discoveries: what a bard of Lore may learn from clerics, druids and wizards."""
    from dndllm26.game.spell_lists import class_list, top_level

    best = top_level("Bard", character.level)
    own = set(class_list("Bard"))
    found = dict.fromkeys(
        [*_BORROWED, *(key for klass in ("Wizard", "Cleric", "Druid") for key in class_list(klass))]
    )
    keys = [key for key in found if SPELLS[key].level <= best and key not in own]
    ordered = [*(key for key in keys if key in _BORROWED),
               *sorted((key for key in keys if key not in _BORROWED),
                       key=lambda key: (-SPELLS[key].level, SPELLS[key].name))]  # fmt: skip
    return {
        key: (
            f"{SPELLS[key].name} "
            f"({f'level {SPELLS[key].level}' if SPELLS[key].level else 'cantrip'})",
            SPELLS[key].text,
        )
        for key in ordered
    }


def _forms(character: Character) -> Options:
    from dndllm26.game.wild_shape import forms_for

    return forms_for(character)


def _kinds(*names: str) -> Options:
    return {name: (name.capitalize(), f"{name.capitalize()} damage") for name in names}


_BORROWED = ("fireball", "spirit_guardians", "counterspell", "shield", "haste")


_FIRST = ("precision_attack", "trip_attack", "riposte", "menacing_attack", "parry",
          "feinting_attack", "rally", "goading_attack", "pushing_attack")  # fmt: skip
CHOICES: dict[str, Choice] = {
    "maneuvers": Choice(
        "battle_master", 3, "Maneuvers", "What you can spend superiority dice on.",
        {key: MANEUVERS[key] for key in sorted(
            MANEUVERS, key=lambda key: _FIRST.index(key) if key in _FIRST else len(_FIRST))},
        _maneuvers_known, free=False,
        swaps="A maneuver can be swapped at levels 7, 10 and 15.",
    ),
    "prey": Choice(
        "hunter", 3, "Hunter's Prey", FREELY,
        {
            "colossus_slayer": ("Colossus Slayer", "Once a turn 1d8 more to a foe that's already "
                                "hurt"),
            "horde_breaker": ("Horde Breaker", "Once a turn a second swing, at another foe"),
        },
    ),
    "tactics": Choice(
        "hunter", 7, "Defensive Tactics", FREELY,
        {
            "multiattack_defense": ("Multiattack Defense", "A foe that hits you has disadvantage "
                                    "on its other attacks that turn"),
            "escape_the_horde": ("Escape the Horde", "Parting swings at you have disadvantage"),
        },
    ),
    "beast": Choice(
        "beast_master", 3, "Your beast", FREELY,
        {
            "beast_of_the_land": ("Beast of the Land", "A wolf or the like: tougher, hits harder, "
                                  "and its first strike in a fight can knock a foe down"),
            "beast_of_the_sky": ("Beast of the Sky", "A hawk or the like: it strikes the back "
                                 "lane too"),
        },
    ),
    "discoveries": Choice(
        "lore", 6, "Magical Discoveries", "Spells from the cleric, druid and wizard lists, always "
        "ready.", _discoveries, lambda _level: 2, free=False,
        swaps="A discovery can be swapped with each new level.",
    ),
    "wild_form": Choice(
        "Druid", 2, "Your beast form", "What you become with Wild Shape. " + FREELY, _forms,
    ),
    "terrain": Choice(
        "land", 3, "Your land", "It decides your circle's spells and, later, what you resist. "
        + FREELY,
        {
            "temperate": ("Temperate", "Misty Step, Shocking Grasp, Sleep; later Lightning Bolt. "
                          "Resist lightning at level 10"),
            "arid": ("Arid", "Blur, Burning Hands, Fire Bolt; later Fireball and Blight. Resist "
                     "fire at level 10"),
            "polar": ("Polar", "Hold Person, Ray of Frost; later Ice Storm and Cone of Cold. "
                      "Resist cold at level 10"),
            "tropical": ("Tropical", "Acid Splash, Ray of Sickness, Web; later Stinking Cloud, "
                         "Polymorph and Insect Plague. Resist poison at level 10"),
        },
    ),
    "element": Choice(
        "draconic", 6, "Your element", "You resist it, and its spells hit harder. " + FREELY,
        _kinds("fire", "acid", "cold", "lightning", "poison"),
    ),
    "resilience": Choice(
        "fiend", 10, "Fiendish Resilience", "The damage you resist. " + FREELY,
        _kinds("fire", "cold", "necrotic", "poison", "psychic", "radiant", "acid", "lightning",
               "thunder"),
    ),
}  # fmt: skip


def _sheet(character: Character) -> dict[str, Any]:
    return json.loads(character.resources_json or "{}")


def _open(character: Character, sheet: dict[str, Any]) -> dict[str, Choice]:
    return {
        key: choice
        for key, choice in CHOICES.items()
        if choice.path in {sheet.get("subclass"), character.character_class}
        and character.level >= choice.level
    }


def picks(character: Character, key: str) -> list[str]:
    """What this hero has chosen, open places filled with the usual picks."""
    sheet = _sheet(character)
    choice = _open(character, sheet).get(key)
    if choice is None:
        return []
    options = choice.open_to(character)
    chosen = [one for one in sheet.get(PICKS, {}).get(key, []) if one in options]
    rest = [one for one in options if one not in chosen]
    return [*chosen, *rest][: choice.count(character.level)]


def picked(character: Character, one: str) -> bool:
    return any(one in picks(character, key) for key in CHOICES)


def learn(character: Character, old_level: int, new_level: int) -> None:
    """New maneuvers bring the chance to swap an old one, new bard levels a discovery."""
    sheet = _sheet(character)
    fresh = {
        "battle_master": sum(old_level < at <= new_level for at in NEW_MANEUVERS),
        "lore": max(0, new_level - max(6, old_level)),
    }.get(str(sheet.get("subclass")), 0)
    if fresh:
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
    if unknown := [one for one in wanted if one not in choice.open_to(character)]:
        raise ValidationError(f"{unknown[0]} isn't one of the choices.")
    if len(wanted) > choice.count(character.level):
        raise ValidationError(f"{character.name} can have {choice.count(character.level)}.")
    before = sheet.get(PICKS, {}).get(key, [])
    lost = len([one for one in before if one not in wanted])
    if lost and not choice.free:
        swaps = int(sheet.get(SWAPS, 0))
        if lost > swaps:
            raise ConflictError(choice.swaps)
        sheet[SWAPS] = swaps - lost
    sheet[PICKS] = {**sheet.get(PICKS, {}), key: wanted}
    character.resources_json = json.dumps(sheet)
    session.add(character)
    session.commit()
    session.refresh(character)
    return character


def path_card(character: Character) -> dict[str, Any] | None:
    """The hero's path for the Party sheet: what it gives, what's to come, what's left today. A
    druid without a path yet has a beast form to choose."""
    from dndllm26.game.allies import beast_hp

    sheet = _sheet(character)
    path, still_open = path_of(sheet.get("subclass")), _open(character, sheet)
    if path is None and not still_open:
        return None
    return {
        "name": path.name if path else "Wild Shape",
        "summary": path.summary if path else "Fight as a beast.",
        "features": [
            {"level": level, "name": name, "text": text, "reached": level <= character.level}
            for level, name, text in (path.features if path else ())
        ],
        "pools": [
            *pools_of(character, sheet),
            *(
                [{"name": "Your beast's HP", "left": beast[0], "most": beast[1]}]
                if (beast := beast_hp(character))
                else []
            ),
        ],
        "notes": _notes(character, sheet),
        "choices": [
            _choice_card(character, sheet, key, choice) for key, choice in still_open.items()
        ],
    }


def _notes(character: Character, sheet: dict[str, Any]) -> list[str]:
    """What the day has brought: visions, an omen, how much is left of a wizard's ward."""
    from dndllm26.game.path_magic import ward_most
    from dndllm26.game.portents import portents_of

    found = []
    if sheet.get("subclass") == "divination":
        seen = portents_of(sheet)
        found.append(f"Portents: {', '.join(map(str, seen))}" if seen else "No portents left")
    if omen := sheet.get("omen"):
        found.append(f"Today's omen: {omen}")
    if most := ward_most(character):
        found.append(f"Arcane Ward: {int(sheet.get('arcane_ward', most))} of {most}")
    return found


def _choice_card(
    character: Character, sheet: dict[str, Any], key: str, choice: Choice
) -> dict[str, Any]:
    options = choice.open_to(character)
    return {
        "key": key,
        "label": choice.label,
        "note": choice.note,
        "count": choice.count(character.level),
        "options": [{"key": one, "name": name, "text": text}
                    for one, (name, text) in options.items()],
        "chosen": picks(character, key),
        "fixed": []
        if choice.free or int(sheet.get(SWAPS, 0)) > 0
        else [one for one in sheet.get(PICKS, {}).get(key, []) if one in options],
    }  # fmt: skip
