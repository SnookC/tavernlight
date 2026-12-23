"""Upcasting: a spell cast with a higher slot than it needs grows stronger, as in the rules.

Each slot level above the spell's own adds the listed dice (Magic Missile one more dart,
Fireball another d6, Cure Wounds another d8, Scorching Ray another ray, and so on).
"""

from __future__ import annotations

import re
from collections import Counter

UPCAST: dict[str, str] = {
    "magic_missile": "1d4+1",
    "divine_smite": "1d8",
    "cure_wounds": "1d8",
    "healing_word": "1d4",
    "mass_cure_wounds": "1d8",
    "burning_hands": "1d6",
    "thunderwave": "1d8",
    "guiding_bolt": "1d6",
    "dissonant_whispers": "1d6",
    "hail_of_thorns": "1d10",
    "scorching_ray": "2d6",
    "shatter": "1d8",
    "moonbeam": "1d10",
    "fireball": "1d6",
    "lightning_bolt": "1d6",
    "call_lightning": "1d10",
    "spirit_guardians": "1d8",
    "ice_storm": "1d8",
    "cone_of_cold": "1d8",
}
SLEEP_PER_LEVEL = 2  # Sleep's pool grows by 2d8 per extra level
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
