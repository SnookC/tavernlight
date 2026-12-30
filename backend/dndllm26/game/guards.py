"""Spells that stand between a hero and harm: Resistance, Warding Bond, Antilife Shell, Globe of
Invulnerability, and the Aura of Life that sets a friend on their feet again."""

from __future__ import annotations

from collections.abc import Sequence

from dndllm26.db.models import Combatant
from dndllm26.game.dice import roll_formula
from dndllm26.game.edges import conditions_of
from dndllm26.game.monsters import kind_of
from dndllm26.game.spell_states import CASTERS, Roller, holds, key_of, sheet_of, write

SPARED = "spared"  # on the sheet: Resistance has done its work since the last turn
UNLIVING = frozenset({"undead", "construct"})


def spared(
    target: Combatant, damage: int, everyone: Sequence[Combatant], events: list[str],
    roll: Roller = roll_formula,
) -> int:  # fmt: skip
    """What is left of a foe's damage. Warding Bond halves all of it, and the caster at the other end takes
    as much as the friend does."""
    if damage <= 0 or target.side != "party":
        return damage
    states = conditions_of(target)
    if "resisting" in states and not sheet_of(target).get(SPARED):
        less = min(damage, roll("1d4").total)
        damage -= less
        write(target, {**sheet_of(target), SPARED: True})
        events.append(f"{target.name} takes {less} less (Resistance).")
    if "bonded" in states:
        damage //= 2
        by = (holds(target).get("bonded") or {}).get("by")
        other = next((one for one in everyone if one.id == by and one is not target), None)
        if other is not None and other.current_hp > 0 and damage:
            other.current_hp = max(0, other.current_hp - damage)
            events.append(f"{other.name} feels it too, and takes {damage} (Warding Bond).")
    return damage


def out_of_reach(attacker: Combatant, target: Combatant, melee: bool, events: list[str]) -> bool:
    """Antilife Shell: nothing alive gets close enough to touch."""
    if not melee or "shelled" not in conditions_of(target):
        return False
    if kind_of(key_of(attacker)) in UNLIVING:
        return False
    events.append(f"{attacker.name} can't get through the shell around {target.name}.")
    return True


def globed(attacker: Combatant, target: Combatant) -> bool:
    """No caster's blast goes through a Globe of Invulnerability."""
    return "globe" in conditions_of(target) and key_of(attacker) in CASTERS


def new_round(everyone: Sequence[Combatant], events: list[str]) -> None:
    """The party's turns come round again."""
    for item in everyone:
        if item.side != "party":
            continue
        sheet = sheet_of(item)
        if sheet.pop(SPARED, None):
            write(item, sheet)
        if (
            "life_aura" in conditions_of(item) and item.current_hp <= 0 and not item.defeated
            and item.death_failures < 3
        ):  # fmt: skip
            item.current_hp = 1
            item.death_successes = item.death_failures = 0
            events.append(f"{item.name} opens their eyes and gets up with 1 HP (Aura of Life).")
