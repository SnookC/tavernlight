"""Things to throw: acid, alchemist's fire, holy water, oil and nets, as in the 2024 equipment list;
ball bearings to spill, and a vial of poison for the blade.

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
    "throw_oil": ("flask of oil", "oil", "oil flask"),
    "throw_net": ("net",),
    "spill_ball_bearings": ("ball bearings", "bag of ball bearings"),
    "coat_with_poison": ("basic poison", "vial of basic poison", "vial of poison", "poison"),
}
FIXED_DC = {"spill_ball_bearings": 10}
NET_DC = 10  # to tear free of it
OIL_BURNS = 5
HOLY = ("undead", "fiend")
BURN = "1d4"


def flask_in_pack(character: Character, action_id: str) -> tuple[str, int]:
    """(the entry's name, how many) of what this action throws; ('', 0) with none."""
    for name, count in carried(character):
        if name in FLASKS.get(action_id, ()):
            return name, count
    return "", 0


def throw_dc(character: Character, action_id: str = "") -> int:
    if action_id in FIXED_DC:
        return FIXED_DC[action_id]
    return 8 + modifier(character, "dexterity") + proficiency_bonus(character.level)
