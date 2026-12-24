"""Upcasting: a spell cast with a higher slot than it needs grows stronger, as in the rules.

Each slot level above the spell's own adds the listed dice (Magic Missile one more dart,
Fireball another d6, Cure Wounds another d8, Scorching Ray another ray, and so on).
"""

from __future__ import annotations

import re
from collections import Counter

from dndllm26.game.spells import SPELLS

UPCAST: dict[str, str] = {
    key: spell.up for key, spell in SPELLS.items() if spell.up and not spell.up.startswith("=")
}
_TERM = re.compile(r"([+-]?)\s*(\d+)(?:d(\d+))?")


def _parse(formula: str) -> tuple[Counter, int]:
    dice: Counter = Counter()
    constant = 0
    for sign, count, sides in _TERM.findall(formula.replace(" ", "")):
        value = -int(count) if sign == "-" else int(count)
        if sides:
            dice[int(sides)] += value
        else:
            constant += value
    return dice, constant


def merge_dice(base: str, extra: str) -> str:
    """'3d4+3' + '1d4+1' -> '4d4+4'."""
    dice, constant = _parse(base)
    more, more_constant = _parse(extra)
    dice.update(more)
    constant += more_constant
    order = [sides for sides in dict.fromkeys([*_parse(base)[0], *more]) if dice[sides] > 0]
    text = "+".join(f"{dice[sides]}d{sides}" for sides in order)
    if constant:
        text += f"{constant:+d}"
    return text


def upcast_formula(formula: str, spell: str, extra_levels: int) -> str:
    bonus = UPCAST.get(spell)
    if not bonus or extra_levels <= 0:
        return formula
    for _ in range(extra_levels):
        formula = merge_dice(formula, bonus)
    return formula
