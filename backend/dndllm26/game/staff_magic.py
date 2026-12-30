"""Weapons that strike with a caster's own ability: Shillelagh, and True Strike (2024 rules)."""

from __future__ import annotations

from dndllm26.db.models import Character
from dndllm26.game.scores import modifier

STAVES = frozenset({"club", "quarterstaff"})


def staff_ready(character: Character) -> bool:
    from dndllm26.game.weapons import main_weapon

    return main_weapon(character)[0] in STAVES


def _plus(character: Character) -> tuple[int, int]:
    """What magic and fighting style add: (to hit, to damage)."""
    from dndllm26.game.fighting_styles import attack_bonus, damage_bonus
    from dndllm26.game.magic_items import worn_bonuses

    magic = worn_bonuses(character)
    return magic["attack"] + attack_bonus(character), magic["damage"] + damage_bonus(character)


def staff_numbers(character: Character) -> tuple[int, str]:
    """(attack bonus, damage) of a club or staff under Shillelagh: the casting ability in place of
    Strength, and a d8 that grows at levels 5, 11 and 17."""
    from dndllm26.game.casting import spell_ability
    from dndllm26.game.catalog import proficiency_bonus

    level = character.level
    die = "2d6" if level >= 17 else "1d12" if level >= 11 else "1d10" if level >= 5 else "1d8"
    own = modifier(character, spell_ability(character))
    hit, hurt = _plus(character)
    more = max(0, own) + hurt
    return own + proficiency_bonus(level) + hit, f"{die}+{more}" if more else die


def true_strike_edge(character: Character) -> int:
    """How much better (or worse) the casting ability is than the one the weapon asks for."""
    from dndllm26.game.casting import spell_ability
    from dndllm26.game.weapons import weapon_ability

    return modifier(character, spell_ability(character)) - modifier(
        character, weapon_ability(character)
    )
