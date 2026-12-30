"""What turns up in a great foe's hoard: magic that suits the party's level and hands.

Low-level heroes find mostly uncommon things; legends wait for the high levels. About a third of
finds are weapons, armour and shields the party can use, the way a kind Game Master stocks a
hoard; the rest come from the whole treasury, minus what nobody present could attune to.
"""

from __future__ import annotations

from collections.abc import Sequence

from dndllm26.db.models import Character
from dndllm26.game.ammunition import SHOOTS
from dndllm26.game.dice import RandomSource, roll_formula
from dndllm26.game.treasury import BY_NAME, Item, carried, identify, may_attune

# From this level: how the rarities share a hundred.
SHARES: tuple[tuple[int, tuple[tuple[str, int], ...]], ...] = (
    (17, (("uncommon", 5), ("rare", 25), ("very rare", 45), ("legendary", 25))),
    (11, (("uncommon", 20), ("rare", 45), ("very rare", 30), ("legendary", 5))),
    (5, (("uncommon", 55), ("rare", 38), ("very rare", 7))),
    (1, (("uncommon", 85), ("rare", 15))),
)
GEAR_SHARE = 35
SWORDS = frozenset({"longsword", "shortsword", "greatsword", "rapier", "scimitar"})
# Not worth rolling as treasure: too ordinary, or bought in any town.
PLAIN = frozenset({"healing potion", "antitoxin", "rainbow egg", "potion of poison"})


def _roll(sides: int, dice: RandomSource | None) -> int:
    if sides < 2:
        return 1
    return roll_formula(f"1d{sides}", random_source=dice).total


def rarity_for(level: int, dice: RandomSource | None = None) -> str:
    shares = next(table for start, table in SHARES if level >= start)
    roll = _roll(100, dice)
    for rarity, share in shares:
        if roll <= share:
            return rarity
        roll -= share
    return shares[-1][0]


def gear_for(character: Character, rarity: str) -> list[str]:
    """Magic weapons, armour and shields of this rarity that this hero would use."""
    from dndllm26.game.armor import ARMOR, training_of, worn_armor
    from dndllm26.game.weapons import RANGED, TWO_HANDED_NAMES, main_weapon

    weapon = main_weapon(character)[0]
    armour = worn_armor(character)
    training = training_of(character)
    plus = {"uncommon": 1, "rare": 2, "very rare": 3}.get(rarity, 0)
    found = []
    if weapon and plus:
        found.append(f"+{plus} {weapon}")
    if weapon in SHOOTS and plus:
        found.append(f"+{plus} {SHOOTS[weapon]} (10)")
    if weapon in SHOOTS and rarity == "very rare":
        found += [f"{SHOOTS[weapon]} of {kind} slaying" for kind in ("dragon", "undead", "fiend")]
    if weapon and weapon not in RANGED:
        found += {
            "rare": [f"flame tongue {weapon}", f"giant slayer {weapon}", f"dragon slayer {weapon}"],
        }.get(rarity, [])
    if weapon and rarity == "rare":
        found.append(f"vicious {weapon}")
    if weapon in SWORDS:
        found += {
            "rare": [f"{weapon} of life stealing", f"{weapon} of wounding"],
            "very rare": [f"frost brand {weapon}", f"{weapon} of sharpness", f"dancing {weapon}"],
            "legendary": [f"vorpal {weapon}", f"luck blade {weapon}"],
        }.get(rarity, [])
    if weapon and rarity == "uncommon":
        found.append(f"{weapon} of warning")
    if weapon and rarity == "very rare":
        found.append(f"nine lives stealer {weapon}")
    if weapon and rarity == "legendary" and weapon not in RANGED:
        found.append(f"defender {weapon}")
    if armour:
        metal = ARMOR[armour][0] in {"medium", "heavy"} and "hide" not in armour
        found += {
            "uncommon": [f"mithral {armour}", f"adamantine {armour}"] if metal else [],
            "rare": [f"+1 {armour}", f"{armour} of fire resistance", f"{armour} of cold resistance",
                     f"{armour} of poison resistance"],
            "very rare": [f"+2 {armour}"],
            "legendary": [f"+3 {armour}"],
        }.get(rarity, [])  # fmt: skip
    if "shield" in training and plus and weapon not in TWO_HANDED_NAMES:
        found.append(f"+{plus} shield")
    return found


def _suits(item: Item, party: Sequence[Character]) -> bool:
    return not party or any(not may_attune(member, item) for member in party)


def treasure_pool(
    rarity: str, party: Sequence[Character] = (), *, cursed: bool = False
) -> list[str]:
    """Everything in the treasury of this rarity that somebody here could use. Nobody sells or makes
    a cursed thing; only a hoard may hold one."""
    owned = {name for member in party for name, _count in carried(member)}
    return [
        name
        for name, item in BY_NAME.items()
        if item.rarity == rarity
        and name not in PLAIN
        and (cursed or not item.curse)
        and (item.kind == "potion" or name not in owned)
        and _suits(item, party)
    ]


def pick_treasure(party: Sequence[Character] = (), dice: RandomSource | None = None) -> str:
    """One magic item for a hoard, fit for this party."""
    level = max((member.level for member in party), default=1)
    rarity = rarity_for(level, dice)
    owned = {name for member in party for name, _count in carried(member)}
    gear = [name for member in party for name in gear_for(member, rarity) if name not in owned]
    if gear and _roll(100, dice) <= GEAR_SHARE:
        return gear[_roll(len(gear), dice) - 1]
    pool = treasure_pool(rarity, party, cursed=True)
    return pool[_roll(len(pool), dice) - 1]


def fitting_treasure(party: Sequence[Character], count: int, seed: int) -> list[str]:
    """A few finds that would suit the party, for the Game Master to choose from."""
    import random

    dice = random.Random(seed)
    found: list[str] = []
    for _ in range(count * 6):
        name = pick_treasure(party, dice)
        if name not in found and identify(name):
            found.append(name)
        if len(found) == count:
            break
    return found
