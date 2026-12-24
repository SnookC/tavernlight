"""Weapon damage dice, with the feats and styles that change how they fall.

- Great Weapon Fighting: with two hands on the weapon, a 1 or 2 on its dice counts as 3.
- Savage Attacker: the weapon's own dice are rolled twice, and the better roll kept.
- Piercer: with a piercing weapon, the lowest die is rolled again if it's below average.
- Critical hits roll every die twice; Piercer adds one more.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Collection
from dataclasses import dataclass

from dndllm26.game.dice import RandomSource, RollResult, roll_formula

_GROUP = re.compile(r"(\d*)d(\d+)")
_MODIFIER = re.compile(r"([+-]\d+)$")
Roller = Callable[..., RollResult]


@dataclass(frozen=True)
class Grip:
    """How the weapon is held and what it does."""

    kind: str = "slashing"
    two_handed: bool = False
    melee: bool = True


def _dice(
    count: int, sides: int, roll: Roller, dice: RandomSource | None, *, floor: bool
) -> list[int]:
    faces = [roll(f"1d{sides}", random_source=dice).total for _ in range(count)]
    return [max(3, face) if floor and face < 3 else face for face in faces]


def weapon_roll(
    formula: str,
    *,
    feats: Collection[str] = (),
    style: str | None = None,
    grip: Grip = Grip(),
    critical: bool = False,
    first: bool = True,
    roll: Roller = roll_formula,
    dice: RandomSource | None = None,
) -> int:
    """Roll a weapon's damage: its own dice come first in the formula, then any others (Sneak
    Attack), then the bonus. `first` is the turn's first hit, for things that work once a turn."""
    groups = [(int(count or 1), int(sides)) for count, sides in _GROUP.findall(formula)]
    bonus = _MODIFIER.search(formula)
    total = int(bonus.group(1)) if bonus else 0
    if not groups:
        return roll(formula, random_source=dice).total
    steady = style == "great_weapon_fighting" and grip.two_handed and grip.melee
    count, sides = groups[0]
    own = _dice(count, sides, roll, dice, floor=steady)
    if first and "savage_attacker" in feats:
        again = _dice(count, sides, roll, dice, floor=steady)
        own = max(own, again, key=sum)
    if critical:
        own += _dice(count, sides, roll, dice, floor=steady)
    if "piercer" in feats and grip.kind == "piercing":
        if critical:
            own += _dice(1, sides, roll, dice, floor=steady)
        lowest = min(range(len(own)), key=own.__getitem__)
        if first and own[lowest] * 2 < sides + 1:
            own[lowest] = _dice(1, sides, roll, dice, floor=steady)[0]
    total += sum(own)
    for count, sides in groups[1:]:
        total += sum(_dice(count * (2 if critical else 1), sides, roll, dice, floor=False))
    return total
