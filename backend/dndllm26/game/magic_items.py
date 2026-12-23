"""Magic items in a hero's pack that change the numbers in a fight.

Read from inventory names, so items the GM hands out work as long as they carry the usual name:
"+1 longsword", "+2 shield", "+1 chain mail", "cloak of protection", "ring of protection",
"bracers of defense". A weapon bonus counts once (the best weapon carried).
"""

from __future__ import annotations

import re
from collections.abc import Iterable

from dndllm26.game.inventory import parse_entry

WEAPONS = (
    "sword", "longsword", "shortsword", "greatsword", "rapier", "scimitar", "dagger", "axe",
    "handaxe", "battleaxe", "greataxe", "mace", "warhammer", "hammer", "maul", "spear",
    "javelin", "trident", "glaive", "halberd", "pike", "flail", "morningstar", "club",
    "quarterstaff", "staff", "sickle", "whip", "bow", "longbow", "shortbow", "crossbow",
    "light crossbow", "heavy crossbow", "hand crossbow", "sling", "weapon",
)  # fmt: skip
ARMOR = (
    "armor", "armour", "leather armor", "leather armour", "leather", "studded leather",
    "hide", "hide armor", "chain shirt", "chain mail", "chainmail", "scale mail", "breastplate",
    "half plate", "ring mail", "splint", "plate", "plate armor", "plate armour",
)  # fmt: skip
FLAT_ARMOR = {"cloak of protection": 1, "ring of protection": 1, "bracers of defense": 2}
FLAT_ARMOR["bracers of defence"] = 2

_PLUS = re.compile(r"^\+([1-3])\s+(.+)$")

# What great foes may carry, one rolled at random.
TREASURE = (
    "+1 longsword",
    "+1 dagger",
    "+1 longbow",
    "+1 shield",
    "cloak of protection",
    "ring of protection",
    "+1 chain mail",
    "bracers of defense",
    "boots of elvenkind",
    "cloak of elvenkind",
    "eyes of the eagle",
    "gloves of thievery",
    "goggles of night",
    "gloves of swimming and climbing",
    "wand of magic missiles",
)


def _name(entry: str) -> str:
    parsed = parse_entry(entry)
    return parsed[0] if parsed else ""


def _kind(name: str) -> tuple[str, int] | None:
    if name in FLAT_ARMOR:
        return "flat", FLAT_ARMOR[name]
    match = _PLUS.match(name)
    if not match:
        return None
    bonus, rest = int(match.group(1)), match.group(2).strip()
    if rest in WEAPONS:
        return "weapon", bonus
    if rest == "shield":
        return "shield", bonus
    if rest in ARMOR:
        return "armor", bonus
    return None


def item_bonuses(entries: Iterable[str]) -> dict[str, int]:
    weapon = armor = shield = flat = 0
    for entry in entries:
        found = _kind(_name(str(entry)))
        if found is None:
            continue
        kind, bonus = found
        if kind == "weapon":
            weapon = max(weapon, bonus)
        elif kind == "armor":
            armor = max(armor, bonus)
        elif kind == "shield":
            shield = max(shield, bonus)
        else:
            flat += bonus
    return {"attack": weapon, "damage": weapon, "armor": armor + shield + flat}


def describe_item(entry: str) -> str:
    """A short note for magic items (empty for ordinary gear)."""
    from dndllm26.game.scrolls import describe_scroll

    if note := describe_scroll(_name(entry)):
        return note
    from dndllm26.game.wondrous import describe_wondrous

    if note := describe_wondrous(_name(entry)):
        return note
    found = _kind(_name(entry))
    if found is None:
        return ""
    kind, bonus = found
    if kind == "weapon":
        return f"Magic: +{bonus} to hit and damage with weapons"
    return f"Magic: +{bonus} AC"
