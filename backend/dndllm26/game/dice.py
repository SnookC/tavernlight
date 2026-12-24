from __future__ import annotations

import random
import re
from dataclasses import dataclass
from typing import Protocol

ROLL_RE = re.compile(r"^\s*(?:(\d{1,2})?d)?(\d{1,4})([+-]\d{1,3})?\s*$", re.IGNORECASE)
# Several dice of different sizes added up, as in "1d8+3d6+4" (a weapon plus Sneak Attack).
MIXED_RE = re.compile(r"^(\d{1,2}d\d{1,4})((?:\+\d{1,2}d\d{1,4})+)([+-]\d{1,3})?$", re.IGNORECASE)
# A set amount with no dice, as in Heal's 70 hit points: written "=70".
FLAT_RE = re.compile(r"^=(\d{1,3})$")
MAX_DICE = 40  # Meteor Swarm rolls 40d6


class RandomSource(Protocol):
    def randint(self, a: int, b: int) -> int: ...


@dataclass(frozen=True, slots=True)
class RollResult:
    formula: str
    rolls: list[int]
    modifier: int
    total: int


def normalize_formula(formula: str) -> str:
    compact = re.sub(r"\s+", "", formula)
    match = ROLL_RE.match(compact)
    if not match:
        raise ValueError("Use dice notation like d20, 1d20+3, or 2d6.")
    count = int(match.group(1) or "1")
    sides = int(match.group(2))
    modifier = int(match.group(3) or "0")
    if not 1 <= count <= MAX_DICE:
        raise ValueError(f"Roll count must be between 1 and {MAX_DICE}.")
    if not 2 <= sides <= 1_000:
        raise ValueError("Dice sides must be between 2 and 1000.")
    if not -100 <= modifier <= 100:
        raise ValueError("Dice modifier must be between -100 and 100.")
    modifier_text = f"{modifier:+d}" if modifier else ""
    return f"{count}d{sides}{modifier_text}"


def _roll_mixed(compact: str, source: RandomSource) -> RollResult | None:
    match = MIXED_RE.match(compact)
    if not match:
        return None
    groups = [match.group(1), *match.group(2).lstrip("+").split("+")]
    rolls: list[int] = []
    for group in groups:
        count, sides = (int(part) for part in group.lower().split("d"))
        if not 1 <= count <= MAX_DICE or not 2 <= sides <= 1_000:
            raise ValueError("Use dice notation like d20, 1d20+3, or 2d6.")
        rolls.extend(source.randint(1, sides) for _ in range(count))
    modifier = int(match.group(3) or "0")
    return RollResult(formula=compact, rolls=rolls, modifier=modifier, total=sum(rolls) + modifier)


def roll_formula(formula: str, *, random_source: RandomSource | None = None) -> RollResult:
    compact = re.sub(r"\s+", "", formula)
    flat = FLAT_RE.match(compact)
    if flat:
        amount = int(flat.group(1))
        return RollResult(formula=compact, rolls=[], modifier=amount, total=amount)
    if MIXED_RE.match(compact):
        mixed = _roll_mixed(compact, random_source or random.SystemRandom())
        if mixed is not None:
            return mixed
    normalized = normalize_formula(formula)
    match = ROLL_RE.match(normalized)
    if not match:  # pragma: no cover - normalize_formula guarantees this
        raise ValueError("Invalid dice formula.")
    source = random_source or random.SystemRandom()
    count = int(match.group(1) or "1")
    sides = int(match.group(2))
    modifier = int(match.group(3) or "0")
    rolls = [source.randint(1, sides) for _ in range(count)]
    return RollResult(
        formula=normalized,
        rolls=rolls,
        modifier=modifier,
        total=sum(rolls) + modifier,
    )


def outcome_for(total: int, dc: int | None) -> str:
    if dc is None:
        return "rolled"
    return "success" if total >= dc else "failure"
