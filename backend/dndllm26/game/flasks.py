"""Things to throw: acid, alchemist's fire and holy water, as in the Player's Handbook.

The thrower's aim is a save DC (8 + Dexterity + proficiency); a foe that makes its Dexterity save
takes nothing. Alchemist's fire keeps burning at the start of each of the foe's turns. Holy water
only troubles fiends and the undead.
"""

from __future__ import annotations

from dndllm26.db.models import Character
from dndllm26.game.catalog import proficiency_bonus
from dndllm26.game.scores import modifier
from dndllm26.game.treasury import carried

FLASKS: dict[str, tuple[str, ...]] = {
    "throw_acid": ("acid", "vial of acid", "acid vial", "flask of acid"),
    "throw_alchemists_fire": ("alchemist's fire", "flask of alchemist's fire", "alchemists fire"),
    "throw_holy_water": ("holy water", "flask of holy water", "vial of holy water"),
}
HOLY = ("undead", "fiend")
BURN = "1d4"


def flask_in_pack(character: Character, action_id: str) -> tuple[str, int]:
    """(the entry's name, how many) of what this action throws; ('', 0) with none."""
    for name, count in carried(character):
        if name in FLASKS.get(action_id, ()):
            return name, count
    return "", 0


def throw_dc(character: Character) -> int:
    return 8 + modifier(character, "dexterity") + proficiency_bonus(character.level)
