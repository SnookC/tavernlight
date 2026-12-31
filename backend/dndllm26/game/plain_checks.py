"""A skill check that the game rolls by itself, away from the story: at the dice table, at an old device, over the
price of a job. The same rules hold there: exhaustion costs 2 a level, the poisoned and the frightened roll twice and
keep the worse, a halfling's 1 is rolled again, and a rogue's Reliable Talent knows no roll under 10."""

from __future__ import annotations

import json

from dndllm26.db.models import Character
from dndllm26.game.dice import RandomSource, roll_formula
from dndllm26.game.skills import reliable_talent, skill_bonus

SPOILS_IT = ("poisoned", "frightened")


def hindered(character: Character, skill: str) -> str:
    """What gives this hero disadvantage on the check, or ''."""
    from dndllm26.game.armor import stealth_hindrance
    from dndllm26.game.curios import luck_today

    states = {str(one).casefold() for one in json.loads(character.conditions_json or "[]")}
    return (
        next((one for one in SPOILS_IT if one in states), "")
        or ("The Fool" if luck_today(character) == "fool" else "")
        or stealth_hindrance(character, skill)
        or ""
    )


def helped(character: Character, skill: str) -> str:
    """What the hero carries, or drew, that gives advantage on the check, or ''."""
    from dndllm26.game.curios import luck_today
    from dndllm26.game.wondrous import advantage_item

    return advantage_item(character, skill) or (
        "The Jester" if luck_today(character) == "jester" else ""
    )


def check_bonus(character: Character, skill: str) -> int:
    from dndllm26.game.exhaustion import exhaustion_penalty

    return skill_bonus(character, skill) - exhaustion_penalty(character)


def skill_check(
    character: Character,
    skill: str,
    dice: RandomSource | None = None,
    *,
    edge: bool = False,
    worse: bool = False,
) -> tuple[int, int, str]:
    """(the total, the d20 that counts, how it came about: "Insight 14 + 3 = 17")."""
    against, bonus = hindered(character, skill), check_bonus(character, skill)
    up, down = edge or bool(helped(character, skill)), worse or bool(against)
    rolls = [_d20(character, dice) for _die in range(2 if up != down else 1)]
    natural = max(rolls) if up else min(rolls)
    shown = str(natural)
    if len(rolls) == 2:
        shown = f"the {'better' if up else 'worse'} of {rolls[0]} and {rolls[1]}"
        shown += f" ({against})" if down and against else ""
    if natural < 10 and reliable_talent(character, skill):
        shown, natural = f"{shown}, which counts as 10 (Reliable Talent)", 10
    total = natural + bonus
    sign = "+" if bonus >= 0 else "−"
    return total, natural, f"{skill} {shown} {sign} {abs(bonus)} = {total}"


def _d20(character: Character, dice: RandomSource | None) -> int:
    roll = roll_formula("1d20", random_source=dice).total
    if roll == 1 and (character.ancestry or "").casefold() == "halfling":
        return roll_formula("1d20", random_source=dice).total
    return roll
