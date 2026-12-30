"""Weapon masteries (2024 Player's Handbook), fitted to Tavernlight's lanes.

Fighters, Barbarians, Paladins, Rangers and Rogues get an extra effect from the first weapon in
their pack whenever they hit with a Weapon Attack:

- Sap / Push: the foe reels: disadvantage on its next attack.
- Vex: your next attack has advantage.
- Topple: the foe saves (d20+1 against 8 + proficiency + your attack modifier) or falls prone.
- Cleave: the blow carries on into another foe in the same lane (weapon dice only, if it hits).
- Nick: a quick off-hand strike at the same foe (weapon dice only, if it hits).
- Slow: the foe is hobbled; if its side breaks and runs, it can't get away.
- Graze: even a miss deals your attack modifier in damage.
"""

from __future__ import annotations

import json
import re
from collections.abc import Sequence

from dndllm26.db.models import Character, Combatant
from dndllm26.game.bosses import foe_save_bonus, legendary_resistance
from dndllm26.game.dice import RandomSource, roll_formula
from dndllm26.game.inventory import parse_entry
from dndllm26.game.treasury import base_name
from dndllm26.game.weapons import MIND_BLADE, holds_blade

MASTERY_CLASSES = frozenset({"Fighter", "Barbarian", "Paladin", "Ranger", "Rogue"})
MASTERIES: dict[str, str] = {
    "longsword": "sap", "mace": "sap", "spear": "sap", "flail": "sap", "morningstar": "sap",
    "war pick": "sap",
    "rapier": "vex", "shortsword": "vex", "handaxe": "vex", "shortbow": "vex",
    "hand crossbow": "vex", "dart": "vex", "pistol": "vex",
    "battleaxe": "topple", "quarterstaff": "topple", "maul": "topple", "trident": "topple",
    "lance": "topple",
    "warhammer": "push", "greatclub": "push", "pike": "push", "heavy crossbow": "push",
    "greatsword": "graze", "glaive": "graze",
    "greataxe": "cleave", "halberd": "cleave",
    "longbow": "slow", "light crossbow": "slow", "club": "slow", "javelin": "slow",
    "sling": "slow", "whip": "slow", "musket": "slow",
    "dagger": "nick", "scimitar": "nick", "light hammer": "nick", "sickle": "nick",
}  # fmt: skip
FOE_SAVE = "1d20+1"
_DICE = re.compile(r"\d+d\d+")


def weapon_mastery(character: Character) -> tuple[str, str] | None:
    """The hero's weapon and its mastery, if their class trains masteries, or a Weapon Master's one."""
    from dndllm26.game.path_choices import picks

    if character.character_class not in MASTERY_CLASSES:
        from dndllm26.game.weapons import main_weapon

        name = main_weapon(character)[0]
        return (name, MASTERIES[name]) if name in picks(character, "mastered_weapon") else None

    chosen = next(iter(picks(character, "tactical_master")), "own_mastery")
    if holds_blade(character):
        return MIND_BLADE, "vex"
    for entry in json.loads(character.inventory_json or "[]"):
        parsed = parse_entry(entry)
        if not parsed:
            continue
        name = base_name(parsed[0])
        if name in MASTERIES:
            return name, MASTERIES[name] if chosen == "own_mastery" else chosen
    return None


NOTES = {
    "sap": "disadvantage on the foe's next attack",
    "push": "disadvantage on the foe's next attack",
    "vex": "advantage on your next attack",
    "topple": "the foe may fall prone",
    "cleave": "carries into another foe in the same lane",
    "nick": "a quick off-hand strike",
    "slow": "the foe can't run away",
    "graze": "a miss still deals your modifier",
}


def mastery_note(character: Character) -> str:
    """'Longsword mastery (Sap): disadvantage on the foe's next attack', or empty."""
    found = weapon_mastery(character)
    if found is None:
        return ""
    weapon, mastery = found
    return f"{weapon.capitalize()} mastery ({mastery.capitalize()}): {NOTES[mastery]}"


def weapon_dice(formula: str) -> str:
    """'1d8+3' -> '1d8': the dice alone, for strikes that add no modifier."""
    found = _DICE.search(formula)
    return found.group(0) if found else "1d4"


def _conditions(item: Combatant) -> list[str]:
    try:
        return list(json.loads(item.conditions_json or "[]"))
    except (TypeError, ValueError):
        return []


def _add(item: Combatant, condition: str) -> None:
    current = _conditions(item)
    if condition not in current:
        item.conditions_json = json.dumps([*current, condition])


def _strike(
    target: Combatant,
    attack_bonus: int,
    dice_text: str,
    dice: RandomSource | None,
) -> int:
    """A follow-up strike: d20 + bonus against its armour, weapon dice only. Damage dealt."""
    if roll_formula(f"1d20{attack_bonus:+d}", random_source=dice).total < target.armor_class:
        return 0
    damage = roll_formula(dice_text, random_source=dice).total
    target.current_hp = max(0, target.current_hp - damage)
    target.defeated = target.current_hp == 0
    return damage


def mastery_on_hit(
    mastery: str,
    actor: Combatant,
    target: Combatant,
    foes: Sequence[Combatant],
    events: list[str],
    *,
    save_dc: int,
    attack_bonus: int,
    weapon_dice: str,
    dice: RandomSource | None = None,
) -> None:
    """Apply the weapon's mastery after a hit. `foes` is every enemy in the fight."""
    if mastery in {"sap", "push"} and not target.defeated:
        _add(target, "sapped")
        verb = "is knocked off balance" if mastery == "push" else "reels from the blow"
        events.append(f"{target.name} {verb} (disadvantage on its next attack).")
    elif mastery == "vex" and not target.defeated:
        _add(actor, "vexing")
        events.append(
            f"{actor.name} has {target.name}'s measure: advantage on the next attack (Vex)."
        )
    elif mastery == "topple" and not target.defeated:
        if (
            roll_formula("1d20", random_source=dice).total + foe_save_bonus(target, "constitution")
            >= save_dc
        ):
            events.append(f"{target.name} keeps its feet.")
        elif not legendary_resistance(target, events):
            _add(target, "prone")
            events.append(f"{target.name} is knocked prone (Topple).")
    elif mastery == "slow" and not target.defeated:
        _add(target, "slowed")
        events.append(f"{target.name} is hobbled and won't outrun you (Slow).")
    elif mastery == "cleave":
        next_foe = next(
            (
                item
                for item in foes
                if item is not target
                and item.side == "enemy"
                and not item.defeated
                and item.current_hp > 0
                and item.lane == target.lane
            ),
            None,
        )
        if next_foe is not None:
            dealt = _strike(next_foe, attack_bonus, weapon_dice, dice)
            events.append(
                f"The swing carries into {next_foe.name} for {dealt} damage (Cleave)."
                if dealt
                else f"The swing carries on but misses {next_foe.name} (Cleave)."
            )
    elif mastery == "nick" and not target.defeated:
        dealt = _strike(target, attack_bonus, weapon_dice, dice)
        if dealt:
            events.append(f"A quick off-hand strike adds {dealt} damage (Nick).")


def mastery_on_miss(mastery: str, target: Combatant, ability_mod: int, events: list[str]) -> int:
    """Graze: a miss still deals the attack modifier. Returns the damage dealt."""
    if mastery != "graze" or ability_mod <= 0 or target.defeated:
        return 0
    target.current_hp = max(0, target.current_hp - ability_mod)
    target.defeated = target.current_hp == 0
    events.append(f"The blade still grazes {target.name} for {ability_mod} damage (Graze).")
    return ability_mod
