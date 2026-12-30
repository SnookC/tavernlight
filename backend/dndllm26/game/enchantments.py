"""What a magic weapon does when it lands: fire, frost, slaying, and the famous natural 20s."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field

from dndllm26.db.models import Character
from dndllm26.game.bosses import LEGENDARY_ACTORS
from dndllm26.game.damage_types import temper, weapon_type
from dndllm26.game.dice import RandomSource, roll_formula
from dndllm26.game.monsters import kind_of
from dndllm26.game.treasury import Item, base_name, weapon_in_hand

VENOM_FLAG = "venom_used"
VENOM_DC = 15
NO_HEAD = frozenset({"gelatinous_cube", "shadow", "specter"})
_MODIFIER = re.compile(r"[+-]\d+$")


def dice_only(formula: str) -> str:
    """'1d8+3d6+4' -> '1d8+3d6': a critical hit rolls the dice again, not the bonus."""
    return _MODIFIER.sub("", formula)


@dataclass
class Blow:
    """What the magic added to one hit."""

    damage: int = 0
    healing: int = 0
    kinds: set[str] = field(default_factory=set)
    lines: list[str] = field(default_factory=list)


def _burst(
    key: str, dice_text: str, kind: str, critical: bool, dice: RandomSource | None
) -> tuple[int, str]:
    amount = roll_formula(dice_text, random_source=dice).total
    if critical:
        amount += roll_formula(dice_text, random_source=dice).total
    return temper(key, amount, (kind,))


def _loses_its_head(key: str) -> bool:
    return key not in LEGENDARY_ACTORS and key not in NO_HEAD and kind_of(key) != "ooze"


LIFE_DC, GIANT_DC = 15, 17


def _dies_of_it(
    character: Character,
    item: Item,
    key: str,
    foe_hp: int,
    con_save: int,
    dice: RandomSource | None,
) -> bool:
    """A Nine Lives Stealer on anything alive with fewer than 100 HP, for a charge; a Hammer of
    Thunderbolts on a giant, in the hand of somebody with a giant's strength."""
    from dndllm26.game.scores import hammer_of_giants
    from dndllm26.game.wondrous import charges_left

    if item.slays:
        left = charges_left(character, item.name)
        if not left or foe_hp >= 100 or kind_of(key) in {"construct", "undead"}:
            return False
        if roll_formula(f"1d20{con_save:+d}", random_source=dice).total >= LIFE_DC:
            return False
        held = json.loads(character.resources_json or "{}")
        held["wand_charges"] = {**(held.get("wand_charges") or {}), item.name: left - 1}
        character.resources_json = json.dumps(held)
        return True
    return (
        kind_of(key) == "giant"
        and hammer_of_giants(character)
        and roll_formula(f"1d20{con_save:+d}", random_source=dice).total < GIANT_DC
    )


def enchanted_blow(
    character: Character,
    key: str,
    foe: str,
    foe_hp: int,
    *,
    natural: int,
    critical: bool,
    con_save: int = 0,
    sworn: bool = False,
    dice: RandomSource | None = None,
) -> Blow:
    """The extra damage from the magic of the weapon in hand, after the foe's resistances."""
    blow = Blow()
    item: Item | None = weapon_in_hand(character)
    if item is None:
        return blow
    own = weapon_type(base_name(item.name))
    parts = []
    bursts = list(item.hit)
    if item.bane and kind_of(key) in item.bane[0]:
        bursts.append(item.bane[1:])
    if sworn and item.oath:
        bursts.append(("3d6", "weapon"))
    for dice_text, kind in bursts:
        kind = own if kind == "weapon" else kind
        through, verdict = _burst(key, dice_text, kind, critical, dice)
        blow.damage += through
        if verdict == "immune":
            blow.lines.append(f"{foe} is immune to the {item.name}'s {kind}.")
        else:
            parts.append(f"{through} {kind}")
            blow.kinds.add(kind)
    if natural == 20 and item.nat20:
        flat, kind = item.nat20
        drained = not item.drains or kind_of(key) not in {"undead", "construct"}
        through = temper(key, flat, (kind,))[0] if drained else 0
        if through:
            blow.damage += through
            parts.append(f"{through} {kind}")
            if item.drains:
                blow.healing = through
    if natural == 20 and _dies_of_it(character, item, key, foe_hp, con_save, dice):
        blow.damage = max(blow.damage, foe_hp)
        blow.lines.append(
            f"The {item.name} tears the life out of {foe}."
            if item.slays
            else f"The {item.name} comes down on {foe} like the end of the world."
        )
        return blow
    if natural == 20 and item.beheads:
        if _loses_its_head(key):
            blow.damage = max(blow.damage, foe_hp)
            blow.lines.append(f"The {item.name} takes {foe}'s head clean off.")
            return blow
        through, _verdict = _burst(key, "6d8", own, False, dice)
        blow.damage += through
        parts.append(f"{through} {own}")
    if item.venom:
        held = json.loads(character.resources_json or "{}")
        if not held.get(VENOM_FLAG):
            held[VENOM_FLAG] = True
            character.resources_json = json.dumps(held)
            if roll_formula(f"1d20{con_save:+d}", random_source=dice).total < VENOM_DC:
                through, _verdict = _burst(key, "2d10", "poison", critical, dice)
                blow.damage += through
                parts.append(f"{through} poison")
    if parts:
        blow.lines.append(f"The {item.name} deals {' and '.join(parts)} more.")
    return blow
