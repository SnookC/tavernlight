"""Legendary foes, saving throws and Sleep.

By the book, only the truly legendary (adult dragons, vampires, liches, mummy lords, the lords of
hell) can turn a failed save into a success, three times a day. The first four also act between
others' turns: up to three extra blows a round, one after each other creature's turn.
Sleep only takes foes whose current hit points fit inside its 5d8 pool.
"""

from __future__ import annotations

import json
from collections.abc import Sequence

from dndllm26.db.models import Combatant
from dndllm26.game.dice import RandomSource, roll_formula
from dndllm26.game.spells import SPELLS
from dndllm26.game.book_2024 import OLDER
from dndllm26.game.monsters import MONSTERS, keys_where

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


ABILITIES = ("strength", "dexterity", "constitution", "intelligence", "wisdom", "charisma")
# Saving throws from each monster's stat block (SRD 5.1): Str, Dex, Con, Int, Wis, Cha.
FOE_SAVES: dict[str, tuple[int, int, int, int, int, int]] = {
    "adult_dragon": (8, 6, 13, 3, 7, 11), "young_dragon": (6, 4, 9, 2, 4, 8),
    "young_white_dragon": (4, 3, 8, -2, 3, 4), "young_blue_dragon": (5, 4, 8, 2, 5, 7),
    "young_green_dragon": (4, 4, 6, 3, 4, 5), "young_black_dragon": (4, 5, 6, 1, 3, 5),
    "bandit": (0, 1, 1, 0, 0, 0), "bandit_captain": (4, 5, 2, 2, 2, 2),
    "basilisk": (3, -1, 2, -4, -1, -2), "boar": (1, 0, 1, -4, -1, -3),
    "brown_bear": (4, 0, 3, -4, 1, -2), "bugbear": (2, 2, 1, -1, 0, -1),
    "cultist": (0, 1, 0, 0, 0, 0), "dire_wolf": (3, 2, 2, -4, 1, -2),
    "ettin": (5, -1, 3, -2, 0, -1), "fire_giant": (7, 3, 10, 0, 2, 5),
    "gargoyle": (2, 0, 3, -2, 0, -2), "gelatinous_cube": (2, -4, 5, -5, -2, -5),
    "ghoul": (1, 2, 0, -2, 0, -2), "giant_rat": (-2, 2, 0, -4, 0, -3),
    "giant_scorpion": (2, 1, 2, -5, -1, -4), "giant_spider": (2, 3, 1, -4, 0, -3),
    "gnoll": (2, 1, 0, -2, 0, -2), "goblin": (-1, 2, 0, 0, -1, -1),
    "guard": (1, 1, 1, 0, 0, 0), "harpy": (1, 1, 1, -2, 0, 1),
    "hell_hound": (3, 1, 2, -2, 1, -2), "hill_giant": (5, -1, 4, -3, -1, -2),
    "hobgoblin": (1, 1, 1, 0, 0, -1), "kobold": (-2, 2, -1, -1, -2, -1),
    "lizardfolk": (2, 0, 1, -2, 1, -2), "mage": (-1, 2, 0, 6, 4, 0),
    "manticore": (3, 3, 3, -2, 1, -1), "mimic": (3, 1, 2, -3, 1, -1),
    "minotaur": (4, 0, 3, -2, 3, -1), "ogre": (4, -1, 3, -3, -2, -2),
    "orc": (3, 1, 3, -2, 0, 0), "owlbear": (5, 1, 3, -4, 1, -2),
    "priest": (0, 0, 1, 1, 5, 3), "shadow": (-2, 2, 1, -2, 0, -1),
    "skeleton": (0, 2, 2, -2, -1, -3), "specter": (-5, 2, 0, 0, 0, 0),
    "thug": (2, 0, 2, 0, 0, 0), "troll": (4, 1, 5, -2, -1, -2),
    "vampire_spawn": (3, 6, 3, 0, 3, 1), "veteran": (3, 1, 2, 0, 0, 0),
    "werewolf": (2, 1, 2, 0, 0, 0), "wight": (2, 2, 3, 0, 1, 2),
    "wolf": (1, 2, 1, -4, 1, -2), "wyvern": (4, 0, 3, -3, 1, -2),
    "zombie": (1, -2, 3, -4, 0, -3),
    **{key: page["saves"] for key, page in OLDER.items()},  # as the 2024 pages have them
    **{key: monster.saves for key, monster in MONSTERS.items()},
}  # fmt: skip
FOE_SAVE_KEYS = frozenset(FOE_SAVES)
# The save each spell or effect calls for.
SPELL_SAVE_ABILITY: dict[str, str] = {
    **{key: spell.save for key, spell in SPELLS.items() if spell.save},
    **dict.fromkeys(
        ("breath_weapon", "cunning_trip", "throw_acid", "throw_alchemists_fire",
         "throw_holy_water", "throw_oil", "throw_net", "spill_ball_bearings"),
        "dexterity",
    ),
    **dict.fromkeys(("cunning_poison", "stunning_strike", "topple"), "constitution"),
    **dict.fromkeys(("turn_undead", "fey_presence"), "wisdom"),
}  # fmt: skip


def foe_save_bonus(foe: Combatant, ability: str | None = None) -> int:
    """The foe's saving-throw bonus: from its stat block for that ability when given, else a
    rough overall figure."""
    key = _key(foe)
    will = int(json.loads(foe.resources_json or "{}").get("will") or 0)  # nemesis.py
    if ability in ABILITIES and key in FOE_SAVES:
        return FOE_SAVES[key][ABILITIES.index(ability)] + will
    if key in MONSTERS:  # no ability named: the middle of its six
        return sorted(MONSTERS[key].saves)[3] + will
    return SAVE_BONUS.get(key, 1) + will


MAGIC_RESISTANT = keys_where("magic_resist")


def _spell_save(foe: Combatant, dice: RandomSource | None, ability: str | None) -> int:
    """The foe's save against a spell: twice, keeping the better, with Magic Resistance."""
    from dndllm26.game.spell_states import save_shift

    states = set(_conditions(foe))
    if ability in {"strength", "dexterity"} and states & HELPLESS:
        return HOPELESS  # someone who can't move can't jump clear
    better = _key(foe) in MAGIC_RESISTANT
    worse = ability == "dexterity" and "restrained" in states
    roll = roll_formula("1d20", random_source=dice).total
    if better != worse:
        second = roll_formula("1d20", random_source=dice).total
        roll = max(roll, second) if better else min(roll, second)
    return roll + foe_save_bonus(foe, ability) + save_shift(foe, ability)


MAX_STRIKES = 3
HOPELESS = -99
HELPLESS = frozenset({"paralyzed", "stunned", "stunned_long", "sleeping"})
LEGENDARY_ACTORS = frozenset({"adult_dragon", "vampire", "lich", "mummy_lord"})
DISABLED = frozenset(
    {"sleeping", "stunned", "paralyzed", "surprised", "banished", "sheep", "laughing", "drowsy",
     "swayed", "fleeing", "stunned_long", "retching", "commanded", "entranced"}
)  # fmt: skip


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
    """How many Legendary Resistances this foe has: three for the truly legendary, else none."""
    key = _key(foe)
    if foe.side != "enemy":
        return 0
    return 3 if key == "adult_dragon" else MONSTERS[key].legendary if key in MONSTERS else 0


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
    ability: str | None = None,
) -> list[Combatant]:
    """Each foe saves against the caster's DC. Returns the ones the spell takes hold of."""
    caught: list[Combatant] = []
    for item in targets:
        if item is None:
            continue
        if item.side != "enemy":
            caught.append(item)
            continue
        if _spell_save(item, dice, ability) >= save_dc:
            events.append(f"{item.name} shakes off {label}.")
        elif not legendary_resistance(item, events):
            caught.append(item)
    return caught


def legendary_actor(enemies: Sequence[Combatant]) -> Combatant | None:
    """The foe who can act between turns, if one stands and isn't helpless."""
    for item in enemies:
        if item.defeated or item.current_hp <= 0 or _key(item) not in LEGENDARY_ACTORS:
            continue
        if not DISABLED.intersection(_conditions(item)):
            return item
    return None


def legendary_strikes(enemies: Sequence[Combatant], party: Sequence[Combatant]) -> int:
    """Legendary actions this round: one after each other creature's turn, three at most."""
    actor = legendary_actor(enemies)
    if actor is None:
        return 0
    others = [
        item
        for item in (*enemies, *party)
        if item is not actor and not item.defeated and item.current_hp > 0
    ]
    return min(MAX_STRIKES, len(others))


def _foe_save_roll(
    foe: Combatant, dice: RandomSource | None = None, ability: str | None = None
) -> int:
    foreseen = _foreseen(foe)
    if foreseen:
        return foreseen + foe_save_bonus(foe, ability)
    if "staggered" in (foe.conditions_json or ""):
        from dndllm26.game.spell_states import drop_state

        drop_state(foe, "staggered")
        return min(_spell_save(foe, dice, ability), _spell_save(foe, dice, ability))
    return _spell_save(foe, dice, ability)


def _foreseen(foe: Combatant) -> int:
    """The d20 a Diviner's Portent has settled for this foe's next save, now used up (or 0)."""
    if "foretold" not in (foe.conditions_json or ""):
        return 0
    from dndllm26.game.spell_states import drop_state, holds

    value = int((holds(foe).get("foretold") or {}).get("amount", 0))
    drop_state(foe, "foretold")
    return value


def foes_saving_for_half(
    targets: Sequence[Combatant],
    save_dc: int,
    label: str,
    events: list[str],
    *,
    dice: RandomSource | None = None,
    ability: str | None = None,
) -> set[int]:
    """Foes save against a damage spell; those who make it take half. Returns their ids. A
    great foe that fails may spend a Legendary Resistance to make it anyway."""
    saved: set[int] = set()
    for item in targets:
        if item.side != "enemy" or item.id is None:
            continue
        if _foe_save_roll(item, dice, ability) >= save_dc or legendary_resistance(item, events):
            saved.add(item.id)
            events.append(f"{item.name} weathers the worst of {label} and takes half.")
    return saved
