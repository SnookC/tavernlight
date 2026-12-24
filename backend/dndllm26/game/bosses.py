"""Great foes fight like bosses.

Each great foe can turn a failed save into a success (Legendary Resistance: dragons twice a fight,
other great foes once). A great foe left standing alone strikes between the party's turns, once
for each standing hero after the first (up to two), so a big party can't simply swarm it.
Sleep only takes foes whose current hit points fit inside its 5d8 pool.
"""

from __future__ import annotations

import json
from collections.abc import Sequence

from dndllm26.db.models import Combatant
from dndllm26.game.dice import RandomSource, roll_formula
from dndllm26.game.loot import GREAT_FOES

SLEEP_POOL = "5d8"
FOE_SAVE = "1d20+1"
# A rough saving-throw bonus per monster (its usual ability bonus plus any proficiency).
# Anything not listed saves at +1.
SAVE_BONUS: dict[str, int] = {
    "young_dragon": 5, "young_white_dragon": 5, "young_blue_dragon": 5,
    "adult_dragon": 8, "fire_giant": 6,
    "young_green_dragon": 5, "young_black_dragon": 5, "wyvern": 3,
    "mage": 3, "priest": 3, "vampire_spawn": 3, "troll": 2, "hill_giant": 1, "ettin": 2,
    "veteran": 2, "bandit_captain": 2, "wight": 2, "specter": 1, "owlbear": 1, "ogre": 0,
    "minotaur": 2, "gargoyle": 1, "mimic": 1, "basilisk": 1, "manticore": 1,
    "hell_hound": 1, "werewolf": 2, "cultist": 1, "zombie": 0, "skeleton": 0,
    "gelatinous_cube": -2, "giant_rat": 0, "kobold": 0, "boar": 0,
}  # fmt: skip


def foe_save_bonus(foe: Combatant) -> int:
    return SAVE_BONUS.get(_key(foe), 1)


MAX_STRIKES = 2
DISABLED = frozenset({"sleeping", "stunned", "paralyzed", "surprised"})


def _key(foe: Combatant) -> str:
    try:
        return str(json.loads(foe.resources_json or "{}").get("enemy_key") or "")
    except (TypeError, ValueError):
        return ""


def _conditions(item: Combatant) -> list[str]:
    try:
        return list(json.loads(item.conditions_json or "[]"))
    except (TypeError, ValueError):
        return []


def resistance_uses(foe: Combatant) -> int:
    """How many Legendary Resistances this foe has in a fight."""
    key = _key(foe)
    if foe.side != "enemy" or key not in GREAT_FOES:
        return 0
    return 3 if key == "adult_dragon" else 2 if key.endswith("dragon") else 1


def legendary_resistance(foe: Combatant, events: list[str]) -> bool:
    """Spend one Legendary Resistance if the foe has any left. True if it was spent."""
    resources = json.loads(foe.resources_json or "{}")
    used = int(resources.get("legendary_used", 0))
    if used >= resistance_uses(foe):
        return False
    resources["legendary_used"] = used + 1
    foe.resources_json = json.dumps(resources)
    events.append(f"{foe.name} refuses to be beaten so easily (Legendary Resistance).")
    return True


def spell_save_targets(
    targets: Sequence[Combatant | None],
    save_dc: int,
    label: str,
    events: list[str],
    *,
    dice: RandomSource | None = None,
) -> list[Combatant]:
    """Each foe saves (d20+1 against the caster's DC). Returns the ones the spell takes hold of."""
    caught: list[Combatant] = []
    for item in targets:
        if item is None:
            continue
        if item.side != "enemy":
            caught.append(item)
            continue
        if roll_formula("1d20", random_source=dice).total + foe_save_bonus(item) >= save_dc:
            events.append(f"{item.name} shakes off {label}.")
        elif not legendary_resistance(item, events):
            caught.append(item)
    return caught


def sleep_takes(
    target: Combatant, *, extra_levels: int = 0, dice: RandomSource | None = None
) -> bool:
    """Sleep rolls 5d8 (2d8 more per slot level above 1st); the foe drops only if its current
    hit points fit inside the total."""
    pool = f"{5 + 2 * max(0, extra_levels)}d8"
    return target.current_hp <= roll_formula(pool, random_source=dice).total


def legendary_strikes(enemies: Sequence[Combatant], party: Sequence[Combatant]) -> int:
    """Extra strikes a lone great foe makes this round: one per standing hero after the first."""
    standing = [item for item in enemies if not item.defeated and item.current_hp > 0]
    if len(standing) != 1 or _key(standing[0]) not in GREAT_FOES:
        return 0
    if DISABLED.intersection(_conditions(standing[0])):
        return 0
    heroes = [item for item in party if not item.defeated and item.current_hp > 0]
    return max(0, min(MAX_STRIKES, len(heroes) - 1))


def _foe_save_roll(foe: Combatant, dice: RandomSource | None = None) -> int:
    return roll_formula("1d20", random_source=dice).total + foe_save_bonus(foe)


def foes_saving_for_half(
    targets: Sequence[Combatant],
    save_dc: int,
    label: str,
    events: list[str],
    *,
    dice: RandomSource | None = None,
) -> set[int]:
    """Foes save against a damage spell; those who make it take half. Returns their ids. A
    great foe that fails may spend a Legendary Resistance to make it anyway."""
    saved: set[int] = set()
    for item in targets:
        if item.side != "enemy" or item.id is None:
            continue
        if _foe_save_roll(item, dice) >= save_dc or legendary_resistance(item, events):
            saved.add(item.id)
            events.append(f"{item.name} weathers the worst of {label} and takes half.")
    return saved
