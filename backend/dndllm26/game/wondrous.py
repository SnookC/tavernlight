"""Magic that helps outside the numbers of a fight, and items that cast spells.

Skills: boots of elvenkind and the like roll a check twice; gloves of thievery add to it.
Casting: a wand, staff, circlet or necklace fires its spells from its own charges, with its own
save DC, so no spell slot is spent. Some charges come back each long rest (a wand of fireballs
regains 1d6+1); using the very last charge of such a wand risks the wand itself: on a 1 on a d20
it crumbles, by the book. A necklace of fireballs never regrows its beads.
"""

from __future__ import annotations

import json
from dataclasses import dataclass

from dndllm26.db.models import Character
from dndllm26.game.dice import RandomSource, roll_formula
from dndllm26.game.inventory import apply_inventory_changes
from dndllm26.game.treasury import BY_NAME, active_items, describe, identify, pack_items, worn_items

WAND_PREFIX = "wand_"
CHARGES = "wand_charges"
CAST_BY_ITEMS = frozenset(spell for item in BY_NAME.values() for spell, _cost in item.spells)
CRUMBLES = frozenset({"wand", "staff"})


def advantage_item(character: Character, skill: str | None) -> str | None:
    """The item that gives advantage on this skill's checks, named for the dice log."""
    if not skill:
        return None
    wanted = skill.casefold()
    for item in worn_items(character):
        if wanted in {name.casefold() for name in item.advantage}:
            return item.name.capitalize()
    return None


def item_skill_bonus(character: Character, skill: str) -> int:
    wanted = skill.casefold()
    return sum(
        bonus
        for item in worn_items(character)
        for name, bonus in item.skill
        if name.casefold() == wanted
    )


def sees_in_dark_with(character: Character) -> bool:
    return any(item.dark_sight for item in worn_items(character))


def describe_wondrous(name: str) -> str:
    return describe(name)


@dataclass(frozen=True)
class Casting:
    """A spell an item will cast: which item, what it costs, and how well it casts."""

    item: str
    left: int
    cost: int
    dc: int  # 0: the caster's own


def _held(character: Character) -> dict[str, int]:
    return dict(json.loads(character.resources_json or "{}").get(CHARGES) or {})


def charges_left(character: Character, name: str) -> int:
    item = identify(name)
    if item is None or not item.charges:
        return 0
    return max(0, min(item.charges, int(_held(character).get(name, item.charges))))


def wand_action(action_id: str) -> str | None:
    """The spell a 'wand_<spell>' action casts, or None for any other action."""
    if not action_id.startswith(WAND_PREFIX):
        return None
    spell = action_id[len(WAND_PREFIX) :]
    return spell if spell in CAST_BY_ITEMS else None


def castings(character: Character) -> dict[str, Casting]:
    """{spell: the item that will cast it} for every charged item that answers to this hero."""
    found: dict[str, Casting] = {}
    for item in active_items(character):
        if not item.spells:
            continue
        left = charges_left(character, item.name)
        for spell, cost in item.spells:
            if left < cost:
                continue
            other = found.get(spell)
            if other is None or (item.fixed_dc, left) > (other.dc, other.left):
                found[spell] = Casting(item.name, left, cost, item.fixed_dc)
    return found


def wands_in_pack(character: Character) -> dict[str, tuple[str, int]]:
    """{spell: (item name, charges left)} for each item that can cast one now."""
    return {spell: (cast.item, cast.left) for spell, cast in castings(character).items()}


def _write(character: Character, charges: dict[str, int]) -> None:
    resources = json.loads(character.resources_json or "{}")
    resources[CHARGES] = charges
    character.resources_json = json.dumps(resources)


def _lose(character: Character, name: str) -> None:
    character.inventory_json = json.dumps(
        apply_inventory_changes(json.loads(character.inventory_json or "[]"), [], [name])
    )


def spend_charge(
    character: Character, name: str, count: int = 1, *, dice: RandomSource | None = None
) -> str:
    """Use up charges. Returns a line if that was the end of the item."""
    from dndllm26.game.subclasses import subclass_of

    if (
        subclass_of(character.resources_json) == "thief"
        and character.level >= 13
        and roll_formula("1d6", random_source=dice).total == 6
    ):
        return f"{character.name} coaxes the {name} without using it up (Use Magic Device)."
    item = identify(name)
    left = charges_left(character, name) - count
    held = _held(character)
    held[name] = max(0, left)
    _write(character, held)
    if left > 0 or item is None:
        return ""
    if item.charges and not item.regains:
        _lose(character, name)
        _write(character, {key: value for key, value in held.items() if key != name})
        return f"The last of the {name} is spent, and its magic with it."
    if item.kind in CRUMBLES and roll_formula("1d20", random_source=dice).total == 1:
        _lose(character, name)
        _write(character, {key: value for key, value in held.items() if key != name})
        return f"The {name} gives its last charge and crumbles to ash."
    return ""


def regain_charges(character: Character, *, dice: RandomSource | None = None) -> list[str]:
    """What a long rest gives back to every charged item carried."""
    lines, held = [], _held(character)
    for item in pack_items(character):
        if not item.charges or not item.regains or item.name not in held:
            continue
        before = charges_left(character, item.name)
        if before >= item.charges:
            continue
        back = (
            int(item.regains)
            if item.regains.isdigit()
            else roll_formula(item.regains, random_source=dice).total
        )
        held[item.name] = min(item.charges, before + back)
        lines.append(
            f"The {item.name} regains {held[item.name] - before} "
            f"(now {held[item.name]} of {item.charges})."
        )
    if lines:
        _write(character, held)
    return lines
