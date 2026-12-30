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
from dndllm26.game.spells import SPELLS
from dndllm26.game.treasury import (
    Item,
    active_items,
    carried,
    describe,
    identify,
    pack_items,
    weapon_in_hand,
    worn_items,
)

WAND_PREFIX = "wand_"
CHARGES = "wand_charges"
STORED = "stored_spells"  # on the sheet: what has been cast into a ring of spell storing
FLASK = "iron_flask"  # on the sheet: who is in the iron flask
MOON = "moon"  # a wish that no item holds
CRUMBLES = frozenset({"wand", "staff"})
# Powers that work only through the weapon in hand, besides the blows themselves.
WITH_THE_WEAPON = frozenset({"dancing_blade", "quick_slash", "guarding_stance", "rod_blade"})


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
    extra: int = 0  # slot levels above the spell's own
    attack: int | None = None  # None: the caster's own
    quick: bool = False  # a bonus action, whatever the spell usually takes
    pool: str = ""  # the spell's own uses, kept apart from the item's charges
    stored: bool = False  # cast into the item by somebody, and gone once it's used

    @property
    def said(self) -> str:
        """What the button says is left."""
        if self.stored:
            return "Stored"
        if not self.cost:
            return "As often as you like"
        if self.pool:
            return f"{self.left} left"
        return f"{self.left} charge{'s' if self.left != 1 else ''}"


def _held(character: Character) -> dict[str, int]:
    return dict(json.loads(character.resources_json or "{}").get(CHARGES) or {})


def charges_left(character: Character, name: str) -> int:
    item = identify(name)
    if item is None or not item.charges:
        return 0
    held = _held(character)
    return max(0, min(item.charges, int(held.get(item.name, held.get(name, item.charges)))))


def _pool(item: str, spell: str) -> str:
    return f"{item}/{spell}"


def _asleep(name: str) -> str:
    """Where the nights an item still has to sleep are kept."""
    return f"{name}/nights"


def nights_left(character: Character, name: str) -> int:
    return int(_held(character).get(_asleep(name), 0))


def wand_action(action_id: str) -> str | None:
    """The spell a 'wand_<spell>' action casts, or None for any other action."""
    if not action_id.startswith(WAND_PREFIX):
        return None
    spell = action_id[len(WAND_PREFIX) :]
    return spell if spell in SPELLS else None


def stored(character: Character) -> list[dict]:
    """Spells cast into a ring or a stone and not yet used, with the numbers of whoever cast them."""
    held = json.loads(character.resources_json or "{}").get(STORED) or []
    working = {item.name for item in active_items(character) if item.stores}
    return [one for one in held if one.get("in") in working]


def _wishes(character: Character) -> int:
    """Wishes left from the card of the Moon, or from an efreeti in a good mood."""
    from dndllm26.game.curios import fated

    return int(fated(character).get("wishes") or 0)


def _in_hand(character: Character, item: Item) -> bool:
    held = weapon_in_hand(character)
    return held is not None and held.name == item.name


def _reads_as(item: Item) -> tuple[tuple[str, int, str], ...]:
    """(spell, cost, pool) for everything the item can cast."""
    return (
        *((spell, cost, "") for spell, cost in item.spells),
        *((spell, 1, _pool(item.name, spell)) for spell, _uses in item.pools),
    )


def _bearers_aim(character: Character) -> int:
    from dndllm26.game.catalog import proficiency_bonus
    from dndllm26.game.scores import modifier

    return modifier(character, "dexterity") + proficiency_bonus(character.level)


def castings(character: Character, *, story: bool = False) -> dict[str, Casting]:
    """{spell: the item that will cast it} for every item that answers to this hero: what it casts in
    a fight, or (`story`) what it casts outside one."""
    from dndllm26.game.story_spells import IN_THE_STORY, READY_MAGIC, STORY

    def own(spell: str) -> int:
        return (SPELLS.get(spell) or STORY[spell]).level

    found: dict[str, Casting] = {}
    held = _held(character)
    trapped = json.loads(character.resources_json or "{}").get(FLASK)
    for item in active_items(character):
        if not (item.spells or item.pools) or held.get(_asleep(item.name)):
            continue
        left = charges_left(character, item.name)
        for spell, cost, pool in _reads_as(item):
            told = spell in STORY or spell in READY_MAGIC or spell in IN_THE_STORY
            if not (told if story else spell in SPELLS):
                continue
            have = held.get(pool, dict(item.pools).get(spell, 0)) if pool else left
            if have < cost:
                continue
            if spell in SPELLS and (SPELLS[spell].does == "smite" or spell in WITH_THE_WEAPON) and (
                SPELLS[spell].power and not _in_hand(character, item)
            ):  # fmt: skip
                continue
            if spell == "flask_trap" and trapped or spell == "flask_release" and not trapped:
                continue
            level = dict(item.at).get(spell, 0)
            above = level - own(spell) if level else 0
            aim = item.fixed_attack or (_bearers_aim(character) if item.aims else None)
            other = found.get(spell)
            if other is None or (item.fixed_dc, have) > (other.dc, other.left):
                found[spell] = Casting(
                    item.name, have, cost, item.fixed_dc, above, aim, item.quick, pool
                )
    if story and (wishes := _wishes(character)):
        found.setdefault("wish", Casting("card of the Moon", wishes, 1, 0, pool=MOON))
    for one in stored(character):
        spell = str(one["spell"])
        if spell in found or (spell in SPELLS) == story:
            continue
        found[spell] = Casting(
            str(one["in"]), 1, 0, int(one["dc"]), int(one["level"]) - own(spell),
            int(one["attack"]), stored=True,
        )  # fmt: skip
    return found


def item_line(spell: str, cast: Casting) -> str:
    """How a button says what an item's casting costs."""
    dc = f"Save DC {cast.dc}. " if cast.dc else ""
    if cast.stored:
        return f"Cast into the {cast.item} earlier. {dc}"
    price = (
        f"{cast.cost} charge{'s' if cast.cost != 1 else ''}" if cast.cost and not cast.pool else ""
    )
    if spell in SPELLS and SPELLS[spell].power:
        return (f"{price}. " if price else "") + dc
    level = f" at level {SPELLS[spell].level + cast.extra}" if cast.extra else ""
    paid = f", for {price}" if price else ""
    said = f"Casts {SPELLS[spell].name}{level} without a spell slot{paid}"
    return f"{said}{f', save DC {cast.dc}' if cast.dc else ''}. "


def wands_in_pack(character: Character) -> dict[str, tuple[str, int]]:
    """{spell: (item name, charges left)} for each item that can cast one now."""
    return {spell: (cast.item, cast.left) for spell, cast in castings(character).items()}


def _write(character: Character, charges: dict[str, int]) -> None:
    resources = json.loads(character.resources_json or "{}")
    resources[CHARGES] = charges
    character.resources_json = json.dumps(resources)


def lose(character: Character, name: str) -> None:
    """Take one of these out of the pack, whatever the pack calls it."""
    pack = json.loads(character.inventory_json or "[]")
    called = next(
        (one for one, _count in carried(character)
         if one == name or ((item := identify(one)) is not None and item.name == name)),
        name,
    )  # fmt: skip
    character.inventory_json = json.dumps(apply_inventory_changes(pack, [], [called]))
    held = _held(character)
    kept = {key: value for key, value in held.items() if key.split("/")[0] != name}
    if kept != held:
        _write(character, kept)


def spend(
    character: Character, spell: str, cast: Casting, *, dice: RandomSource | None = None
) -> str:
    """Take the price of an item's casting. Returns a line if that was the end of the item."""
    if cast.stored:
        resources = json.loads(character.resources_json or "{}")
        kept, gone = [], False
        for one in resources.get(STORED, []):
            if not gone and one["spell"] == spell and one["in"] == cast.item:
                gone = True
                continue
            kept.append(one)
        resources[STORED] = kept
        character.resources_json = json.dumps(resources)
        return ""
    if not cast.cost:
        return ""
    if cast.pool == MOON:
        resources = json.loads(character.resources_json or "{}")
        resources["fated"] = {**(resources.get("fated") or {}), "wishes": cast.left - 1}
        character.resources_json = json.dumps(resources)
        return ""
    if cast.pool:
        _write(character, {**_held(character), cast.pool: cast.left - 1})
        return ""
    return spend_charge(character, cast.item, cast.cost, dice=dice)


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
    name = item.name if item else name
    left = charges_left(character, name) - count
    held = _held(character)
    held[name] = max(0, left)
    if item is not None and item.nights and left <= 0:
        held[_asleep(name)] = item.nights
    _write(character, held)
    if left > 0 or item is None:
        return ""
    if item.charges and not item.regains and not item.absorbs:
        lose(character, name)
        return f"The last of the {name} is spent, and its magic with it."
    if item.kind in CRUMBLES and item.charges > 1 and (
        roll_formula("1d20", random_source=dice).total == 1
    ):  # fmt: skip
        lose(character, name)
        return f"The {name} gives its last charge and crumbles to ash."
    return ""


def regain_charges(
    character: Character, *, dice: RandomSource | None = None, nights: int = 1
) -> list[str]:
    """What dawn gives back to every charged item carried."""
    lines, before_all = [], _held(character)
    held = dict(before_all)
    for item in pack_items(character):
        for spell, uses in item.pools:
            if item.regains and _pool(item.name, spell) in held:
                held[_pool(item.name, spell)] = uses
        sleeping = _asleep(item.name)
        if sleeping in held:
            held[sleeping] = int(held[sleeping]) - nights
            if held[sleeping] > 0:
                continue
            held.pop(sleeping)
            held.pop(item.name, None)
            lines.append(f"The {item.name} can be used again.")
            continue
        if not item.charges or not item.regains or item.name not in held:
            continue
        before = charges_left(character, item.name)
        if before >= item.charges:
            continue
        back = sum(
            int(item.regains)
            if item.regains.isdigit()
            else roll_formula(item.regains, random_source=dice).total
            for _night in range(min(nights, 60))
        )
        held[item.name] = min(item.charges, before + back)
        if item.charges > 1:
            lines.append(
                f"The {item.name} regains {held[item.name] - before} "
                f"(now {held[item.name]} of {item.charges})."
            )
    if held != before_all:
        _write(character, held)
    return lines
