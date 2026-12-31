"""What paths run on: superiority dice, psionic dice, Channel Divinity and things that work so many
times a day.

The sheet keeps what has been *spent* ("path_used"), so a long rest only has to forget it and a
hero who gains a level has the new uses at once. What belongs to the class (Rage, Focus, Bardic
Inspiration, a cleric's Channel Divinity, Wild Shape) stays where it was ("class_uses").
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Any

from dndllm26.db.models import Character
from dndllm26.game.feats import feats_of
from dndllm26.game.scores import modifier

USED = "path_used"
# Kept with the class's own uses: the action that counts them.
OWN_POOLS = {
    "rage": "rage", "focus": "flurry_of_blows", "inspiration": "bardic_inspiration",
    "divinity": "turn_undead", "shape": "wild_shape",
}  # fmt: skip
OWN_NAMES = {
    "rage": "Rage", "focus": "Focus", "inspiration": "Bardic Inspiration",
    "divinity": "Channel Divinity", "shape": "Wild Shape",
}  # fmt: skip


def _steps(*steps: tuple[int, int]) -> Callable[[Character], int]:
    return lambda character: max(
        (count for level, count in steps if character.level >= level), default=0
    )


def _bonus(ability: str, level: int = 1) -> Callable[[Character], int]:
    return lambda character: max(1, modifier(character, ability)) if character.level >= level else 0


@dataclass(frozen=True)
class Pool:
    name: str
    paths: tuple[str, ...]  # the paths (or the class) that have it
    most: Callable[[Character], int]
    short: str = ""  # what a short rest gives back: "all", "one" or nothing
    short_from: int = 1  # the level from which it does


ONCE = _steps((3, 1))
PSI_DICE = _steps((3, 4), (5, 6), (9, 8), (13, 10), (17, 12))
POOLS: dict[str, Pool] = {
    "superiority": Pool("Superiority dice", ("battle_master",), _steps((3, 4), (7, 5), (15, 6)),
                        "all"),
    "insight": Pool("Know Your Enemy", ("battle_master",), _steps((7, 1))),
    "psi": Pool("Psionic dice", ("psi_warrior", "soulknife"), PSI_DICE, "one"),
    "bulwark": Pool("Bulwark of Force", ("psi_warrior",), _steps((15, 1))),
    "telekinesis": Pool("Telekinetic Hold", ("psi_warrior",), _steps((18, 1))),
    "presence": Pool("Intimidating Presence", ("berserker",), _steps((14, 1))),
    "gods_dice": Pool("Warrior of the Gods (d12)", ("zealot",),
                      _steps((3, 4), (6, 5), (12, 6), (17, 7))),
    "war_cry": Pool("Zealous Presence", ("zealot",), _steps((10, 1))),
    "wholeness": Pool("Wholeness of Body", ("open_hand",),
                      _bonus("wisdom", 6)),
    "mercy": Pool("Free Hands of Healing and Harm", ("mercy",),
                  _bonus("wisdom", 11)),
    "last_mercy": Pool("Hand of Ultimate Mercy", ("mercy",), _steps((17, 1))),
    "channel": Pool("Channel Divinity", ("Paladin",), _steps((3, 2), (11, 3)), "one"),
    "glory": Pool("Level 20 feature", ("devotion", "vengeance", "ancients", "glory"),
                  _steps((20, 1))),
    "undying": Pool("Undying Sentinel", ("ancients",), _steps((15, 1))),
    "defense": Pool("Glorious Defense", ("glory",),
                    _bonus("charisma", 15)),
    "dread": Pool("Dread Ambusher", ("gloom_stalker",), _bonus("wisdom")),
    "fey_friend": Pool("Fey Reinforcements", ("fey_wanderer",), _steps((11, 1))),
    "misty": Pool("Misty Wanderer", ("fey_wanderer",),
                  _bonus("wisdom", 15)),
    "veil": Pool("Psychic Veil", ("soulknife",), _steps((13, 1))),
    "rend": Pool("Rend Mind", ("soulknife",), _steps((17, 1))),
    "spell_thief": Pool("Spell Thief", ("arcane_trickster",), _steps((17, 1))),
    # --- Whole classes ------------------------------------------------------------------------
    "persistence": Pool("Persistent Rage", ("Barbarian",), _steps((15, 1))),
    "intervention": Pool("Divine Intervention", ("Cleric",), _steps((10, 1))),
    "resurgence": Pool("Wild Shape into a slot", ("Druid",), _steps((5, 1))),
    "indomitable": Pool("Indomitable", ("Fighter",), _steps((9, 1), (13, 2), (17, 3))),
    "metabolism": Pool("Uncanny Metabolism", ("Monk",), _steps((2, 1))),
    "patron": Pool("Contact Patron", ("Warlock",), _steps((9, 1))),
    "smite": Pool("Free Divine Smite", ("Paladin",), _steps((2, 1))),
    "steed": Pool("Free Find Steed", ("Paladin",), _steps((5, 1))),
    "favored": Pool("Free Hunter's Marks", ("Ranger",),
                    _steps((1, 2), (5, 3), (9, 4), (13, 5), (17, 6))),
    "tireless": Pool("Tireless", ("Ranger",), _bonus("wisdom", 10)),
    "natures_veil": Pool("Nature's Veil", ("Ranger",), _bonus("wisdom", 14)),
    "stroke": Pool("Stroke of Luck", ("Rogue",), _steps((20, 1)), "all"),
    "cunning_magic": Pool("Magical Cunning", ("Warlock",), _steps((2, 1))),
    "signature_1": Pool("First Signature Spell", ("Wizard",), _steps((20, 1)), "all"),
    "signature_2": Pool("Second Signature Spell", ("Wizard",), _steps((20, 1)), "all"),
    # --- Bards --------------------------------------------------------------------------------
    "beguiling": Pool("Beguiling Magic", ("glamour",), ONCE),
    "majesty": Pool("Mantle of Majesty", ("glamour",), _steps((6, 1))),
    "unbreakable": Pool("Unbreakable Majesty", ("glamour",), _steps((14, 1)), "all"),
    # --- Clerics ------------------------------------------------------------------------------
    "war_priest": Pool("War Priest", ("war",), _bonus("wisdom", 3), "all"),
    "flare": Pool("Warding Flare", ("light",), _bonus("wisdom", 3), "all", 6),
    "corona": Pool("Corona of Light", ("light",), _bonus("wisdom", 17)),
    # --- Druids -------------------------------------------------------------------------------
    "moon_step": Pool("Moonlight Step", ("moon",), _bonus("wisdom", 10)),
    "star_map": Pool("Free Guiding Bolts", ("stars",), _bonus("wisdom", 3)),
    "omen": Pool("Cosmic Omen", ("stars",), _bonus("wisdom", 6)),
    # --- Sorcerers ----------------------------------------------------------------------------
    "sorcery": Pool("Sorcery points", ("Sorcerer",), lambda c: c.level if c.level >= 2 else 0),
    "wings": Pool("Dragon Wings", ("draconic",), _steps((14, 1))),
    "dragon": Pool("Dragon Companion", ("draconic",), _steps((18, 1))),
    "tides": Pool("Tides of Chaos", ("wild_magic",), ONCE),
    "tamed": Pool("Tamed Surge", ("wild_magic",), _steps((18, 1))),
    "implosion": Pool("Warping Implosion", ("aberrant",), _steps((18, 1))),
    "balance": Pool("Restore Balance", ("clockwork",), _bonus("charisma", 3)),
    "trance": Pool("Trance of Order", ("clockwork",), _steps((14, 1))),
    "cavalcade": Pool("Clockwork Cavalcade", ("clockwork",), _steps((18, 1))),
    # --- Warlocks -----------------------------------------------------------------------------
    "own_luck": Pool("Dark One's Own Luck", ("fiend",), _bonus("charisma", 6)),
    "hurl": Pool("Hurl Through Hell", ("fiend",), _steps((14, 1))),
    "fey_steps": Pool("Steps of the Fey", ("archfey",), _bonus("charisma", 3)),
    "beguile": Pool("Beguiling Defenses", ("archfey",), _steps((10, 1))),
    "healing_light": Pool("Healing Light (d6)", ("celestial",),
                          lambda c: 1 + c.level if c.level >= 3 else 0),
    "vengeance": Pool("Searing Vengeance", ("celestial",), _steps((14, 1))),
    "clairvoyant": Pool("Clairvoyant Combatant", ("great_old_one",), _steps((6, 1)), "all"),
    "thrall": Pool("Create Thrall", ("great_old_one",), _steps((14, 1))),
    # --- Wizards ------------------------------------------------------------------------------
    "phantasm": Pool("Phantasmal Creature", ("illusion",), _steps((6, 1))),
    "illusory_self": Pool("Illusory Self", ("illusion",), _steps((10, 1)), "all"),
}  # fmt: skip


def most(character: Character, pool: str) -> int:
    """How many this hero has when rested: 0 for a pool that isn't theirs."""
    from dndllm26.game.subclasses import subclass_of

    if pool in OWN_POOLS:
        from dndllm26.game.catalog import CLASSES, COMBAT_ACTIONS, uses_at

        action = OWN_POOLS[pool]
        if action not in CLASSES.get(character.character_class, {}).get("actions", []):
            return 0
        entry = COMBAT_ACTIONS.get(action, {})
        if character.level < int(entry.get("min_level") or 1):
            return 0
        return int(uses_at(action, character.level, int(character.charisma)) or 0)
    found = POOLS[pool]
    from dndllm26.game.folk import folk_of

    owners = {
        subclass_of(character.resources_json), character.character_class, folk_of(character),
        *feats_of(character.resources_json),
    }  # fmt: skip
    if not owners & set(found.paths):
        return 0
    return found.most(character)


def left(sheet: dict[str, Any], character: Character, pool: str) -> int:
    full = most(character, pool)
    if pool in OWN_POOLS:
        return int(sheet.get("class_uses", {}).get(OWN_POOLS[pool], full)) if full else 0
    return max(0, full - int(sheet.get(USED, {}).get(pool, 0)))


def spend(sheet: dict[str, Any], character: Character, pool: str, count: int = 1) -> None:
    if pool in OWN_POOLS:
        uses = sheet.setdefault("class_uses", {})
        uses[OWN_POOLS[pool]] = max(0, left(sheet, character, pool) - count)
        return
    used = sheet.setdefault(USED, {})
    used[pool] = int(used.get(pool, 0)) + count


def can_pay(sheet: dict[str, Any], character: Character, cost: Iterable[tuple[str, int]]) -> bool:
    return all(left(sheet, character, pool) >= count for pool, count in cost)


def pay_from(
    sheet: dict[str, Any], character: Character, cost: Iterable[tuple[str, int]]
) -> None:  # fmt: skip
    for pool, count in cost:
        spend(sheet, character, pool, count)


def short_rest(sheet: dict[str, Any], character: Character) -> list[str]:
    """What an hour's rest gives back. Returns the names of the pools that filled up at all."""
    used = sheet.get(USED, {})
    back = []
    for pool, spent in list(used.items()):
        found = POOLS.get(pool)
        if found is None or not found.short or int(spent) <= 0:
            continue
        if character.level < found.short_from:
            continue
        used[pool] = 0 if found.short == "all" else int(spent) - 1
        back.append(found.name)
    return back


def pools_of(
    character: Character, sheet: dict[str, Any], *, of_class: bool = False
) -> list[dict[str, Any]]:
    """The hero's pools for the Party sheet: name, how many are left, and out of how many. The
    path's, or with `of_class` those of the class itself."""
    from dndllm26.game.folk import folk_of

    return [
        {"name": pool.name, "left": left(sheet, character, key), "most": most(character, key)}
        for key, pool in POOLS.items()
        if (character.character_class in pool.paths) == of_class
        and folk_of(character) not in pool.paths
        and key not in FEAT_POOLS
        and most(character, key)
    ]


def pools_owned(character: Character, sheet: dict[str, Any], owner: str) -> list[dict[str, Any]]:
    """The pools this owner alone brings: a hero's folk."""
    return [
        {"name": pool.name, "left": left(sheet, character, key), "most": most(character, key)}
        for key, pool in POOLS.items()
        if owner in pool.paths and most(character, key)
    ]


def _prowess(character: Character) -> int:
    from dndllm26.game.catalog import proficiency_bonus

    return proficiency_bonus(character.level)


def _born(level: int) -> Callable[[Character], int]:
    def count(character: Character) -> int:
        from dndllm26.game.folk import lineage

        kind = lineage(character)
        return int(
            character.level >= level and any(at == level for at, _spell in kind.magic)
        ) if kind else 0  # fmt: skip

    return count


POOLS.update({
    "giant": Pool("Giant's gift", ("Goliath",), _prowess),
    "large_form": Pool("Large Form", ("Goliath",), _steps((5, 1))),
    "rush": Pool("Adrenaline Rush", ("Orc",), _prowess, "all"),
    "flight": Pool("Draconic Flight", ("Dragonborn",), _steps((5, 1))),
    "hands": Pool("Healing Hands", ("Aasimar",), _steps((1, 1))),
    "celestial": Pool("Celestial Revelation", ("Aasimar",), _steps((3, 1))),
    "lineage_3": Pool("Lineage spell, level 3", ("Elf", "Tiefling"), _born(3)),
    "lineage_5": Pool("Lineage spell, level 5", ("Elf", "Tiefling"), _born(5)),
})  # fmt: skip


def _always(count: int) -> Callable[[Character], int]:
    return lambda _character: count


# What feats bring (feats.py): a spell a day, and the boons' own.
FEAT_POOLS: dict[str, Pool] = {
    "initiate_cleric": Pool("Free Magic Initiate spell", ("magic_initiate_cleric",), _always(1)),
    "initiate_druid": Pool("Free Magic Initiate spell", ("magic_initiate_druid",), _always(1)),
    "initiate_wizard": Pool("Free Magic Initiate spell", ("magic_initiate_wizard",), _always(1)),
    "fey_step": Pool("Free Misty Step", ("fey_touched",), _always(1)),
    "fey_spell": Pool("Free Fey-Touched spell", ("fey_touched",), _always(1)),
    "shadow_veil": Pool("Free Invisibility", ("shadow_touched",), _always(1)),
    "shadow_spell": Pool("Free Shadow-Touched spell", ("shadow_touched",), _always(1)),
    "quick_ritual": Pool("Quick Ritual", ("ritual_caster",), _always(1)),
    "mind_reading": Pool("Free Detect Thoughts", ("telepathic",), _always(1)),
    "guarded_mind": Pool("Guarded Mind", ("mage_slayer",), _always(1), "all"),
    "fate": Pool("Improve Fate", ("boon_fate",), _always(1), "all"),
    "vitality": Pool("Recover Vitality (d10)", ("boon_recovery",), _always(10)),
}  # fmt: skip
POOLS.update(FEAT_POOLS)
