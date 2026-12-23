"""Wondrous items that help outside the numbers of a fight: they work while in the pack.

- Boots or a cloak of elvenkind: advantage on Stealth checks.
- Eyes of the eagle: advantage on Perception checks. Eyes of minute seeing: on Investigation.
- Gloves of swimming and climbing: advantage on Athletics checks.
- Gloves of thievery: +5 to Sleight of Hand checks (and so to picking locks).
- Goggles of night: see in the dark like an elf or a dwarf.
"""

from __future__ import annotations

import json

from dndllm26.db.models import Character
from dndllm26.game.inventory import parse_entry

SKILL_ADVANTAGE: dict[str, str] = {
    "boots of elvenkind": "Stealth",
    "cloak of elvenkind": "Stealth",
    "eyes of the eagle": "Perception",
    "eyes of minute seeing": "Investigation",
    "gloves of swimming and climbing": "Athletics",
}
SKILL_BONUS: dict[str, tuple[str, int]] = {"gloves of thievery": ("Sleight of Hand", 5)}
DARK_SIGHT = frozenset({"goggles of night"})
WONDROUS = (*SKILL_ADVANTAGE, *SKILL_BONUS, *DARK_SIGHT)


def _carried(character: Character) -> list[str]:
    names = []
    for entry in json.loads(character.inventory_json or "[]"):
        parsed = parse_entry(str(entry))
        if parsed:
            names.append(parsed[0].casefold())
    return names


def advantage_item(character: Character, skill: str | None) -> str | None:
    """The carried item that gives advantage on this skill's checks, named for the dice log."""
    if not skill:
        return None
    for name in _carried(character):
        if SKILL_ADVANTAGE.get(name, "").casefold() == skill.casefold():
            return name.capitalize()
    return None


def item_skill_bonus(character: Character, skill: str) -> int:
    return sum(
        bonus
        for name in _carried(character)
        if (entry := SKILL_BONUS.get(name)) and entry[0].casefold() == skill.casefold()
        for bonus in (entry[1],)
    )


def sees_in_dark_with(character: Character) -> bool:
    return any(name in DARK_SIGHT for name in _carried(character))


def describe_wondrous(name: str) -> str:
    name = name.casefold()
    if name in WANDS:
        return f"Magic: fires {WANDS[name].replace('_', ' ')} without a spell slot ({WAND_CHARGES} charges, recharged by a long rest)"
    if name in SKILL_ADVANTAGE:
        return f"Magic: advantage on {SKILL_ADVANTAGE[name]} checks"
    if name in SKILL_BONUS:
        skill, bonus = SKILL_BONUS[name]
        return f"Magic: +{bonus} to {skill} checks"
    if name in DARK_SIGHT:
        return "Magic: see in the dark"
    return ""


# Wands: a spell fired from the wand instead of a slot, while it has charges. Anyone can use
# one. They recharge fully with a long rest.
WAND_PREFIX = "wand_"
WANDS: dict[str, str] = {"wand of magic missiles": "magic_missile"}
WAND_CHARGES = 7


def wand_action(action_id: str) -> str | None:
    """The spell a 'wand_<spell>' action fires, or None for any other action."""
    if not action_id.startswith(WAND_PREFIX):
        return None
    spell = action_id[len(WAND_PREFIX) :]
    return spell if spell in WANDS.values() else None


def _charges(character: Character) -> dict[str, int]:
    return dict(json.loads(character.resources_json or "{}").get("wand_charges") or {})


def wands_in_pack(character: Character) -> dict[str, tuple[str, int]]:
    """{spell: (wand name, charges left)} for each carried wand that still has charges."""
    charges = _charges(character)
    found: dict[str, tuple[str, int]] = {}
    for name in _carried(character):
        if name in WANDS:
            left = int(charges.get(name, WAND_CHARGES))
            if left > 0:
                found[WANDS[name]] = (name, left)
    return found


def spend_charge(character: Character, wand: str) -> None:
    resources = json.loads(character.resources_json or "{}")
    charges = dict(resources.get("wand_charges") or {})
    charges[wand] = max(0, int(charges.get(wand, WAND_CHARGES)) - 1)
    resources["wand_charges"] = charges
    character.resources_json = json.dumps(resources)
