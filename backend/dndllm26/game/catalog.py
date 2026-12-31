from __future__ import annotations

import json
from collections.abc import Sequence
from typing import Any

from dndllm26.game.inventory import starting_coins
from dndllm26.game.book_2024 import OLDER
from dndllm26.game.monsters import MONSTERS
from dndllm26.game.path_moves import move_actions
from dndllm26.game.spells import spell_actions


ABILITIES = ("strength", "dexterity", "constitution", "intelligence", "wisdom", "charisma")
STANDARD_ARRAY = (15, 14, 13, 12, 10, 8)

# Folk and how fast they walk. By the 2024 rules scores are raised by the background, not by birth.
ANCESTRIES: dict[str, dict[str, Any]] = {
    name: {"speed": 35 if name == "Goliath" else 30}
    for name in (
        "Human", "Elf", "Dwarf", "Halfling", "Aasimar", "Dragonborn", "Gnome", "Goliath", "Orc",
        "Tiefling", "Half-Elf", "Half-Orc",
    )
}  # fmt: skip

# Keen Senses (elves) and Menacing (half-orcs): a skill they are always trained in.
ANCESTRY_SKILLS: dict[str, tuple[str, ...]] = {
    "Elf": ("Perception",),
    "Half-Orc": ("Intimidation",),
}
# Dwarven Toughness: one more hit point at every level.
ANCESTRY_HP_PER_LEVEL: dict[str, int] = {"Dwarf": 1}

CLASSES: dict[str, dict[str, Any]] = {
    "Fighter": {
        "array": (15, 14, 14, 10, 12, 8),
        "hit_die": 10,
        "ac": 16,
        "saves": ["strength", "constitution"],
        "skills": ["Athletics", "Perception"],
        "equipment": ["longsword", "shield", "chain mail", "healing potion"],
        "actions": ["weapon_attack", "second_wind", "action_surge"],
    },
    "Rogue": {
        "array": (10, 15, 12, 14, 13, 8),
        "hit_die": 8,
        "ac": 14,
        "saves": ["dexterity", "intelligence"],
        "skills": ["Stealth", "Investigation", "Perception"],
        "equipment": ["shortsword", "shortbow", "leather armor", "thieves' tools"],
        "actions": [
            "weapon_attack",
            "sneak_attack",
            "cunning_trip",
            "cunning_withdraw",
            "cunning_poison",
            "cunning_action",
            "cunning_hide",
            "steady_aim",
        ],
    },
    "Cleric": {
        "array": (13, 10, 14, 8, 15, 12),
        "hit_die": 8,
        "ac": 16,
        "saves": ["wisdom", "charisma"],
        "skills": ["Insight", "Medicine", "Religion"],
        "equipment": ["mace", "shield", "scale mail", "holy symbol"],
        "actions": [
            "weapon_attack",
            "turn_undead",
            "divine_spark",
        ],
    },
    "Wizard": {
        "array": (8, 14, 13, 15, 12, 10),
        "hit_die": 6,
        "ac": 12,
        "saves": ["intelligence", "wisdom"],
        "skills": ["Arcana", "Investigation"],
        "equipment": ["quarterstaff", "spellbook", "component pouch"],
        "actions": [],
    },
    "Ranger": {
        "array": (12, 15, 14, 8, 13, 10),
        "hit_die": 10,
        "ac": 14,
        "saves": ["strength", "dexterity"],
        "skills": ["Survival", "Perception", "Stealth"],
        "equipment": ["longbow", "shortsword", "leather armor", "healer's kit"],
        "actions": [
            "weapon_attack",
        ],
    },
    "Barbarian": {
        "array": (15, 13, 14, 8, 12, 10),
        "hit_die": 12,
        "ac": 14,
        "saves": ["strength", "constitution"],
        "skills": ["Athletics", "Survival"],
        "equipment": ["greataxe", "handaxe (2)", "explorer's pack"],
        "actions": ["weapon_attack", "rage", "reckless_attack"],
    },
    "Paladin": {
        "array": (15, 10, 13, 8, 12, 14),
        "hit_die": 10,
        "ac": 18,
        "saves": ["wisdom", "charisma"],
        "skills": ["Athletics", "Persuasion"],
        "equipment": ["longsword", "shield", "chain mail", "holy symbol"],
        "actions": ["weapon_attack", "lay_on_hands"],
    },
    "Sorcerer": {
        "array": (8, 13, 14, 10, 12, 15),
        "hit_die": 6,
        "ac": 12,
        "saves": ["constitution", "charisma"],
        "skills": ["Arcana", "Persuasion"],
        "equipment": ["light crossbow", "component pouch", "dagger (2)"],
        "actions": [
            "innate_sorcery",
        ],
    },
    "Warlock": {
        "array": (8, 13, 14, 10, 12, 15),
        "hit_die": 8,
        "ac": 13,
        "saves": ["wisdom", "charisma"],
        "skills": ["Arcana", "Deception"],
        "equipment": ["light crossbow", "leather armor", "arcane focus", "dagger (2)"],
        "actions": [],
    },
    "Druid": {
        "array": (10, 12, 14, 13, 15, 8),
        "hit_die": 8,
        "ac": 14,
        "saves": ["intelligence", "wisdom"],
        "skills": ["Nature", "Survival"],
        "equipment": ["quarterstaff", "leather armor", "wooden shield", "druidic focus"],
        "actions": [
            "wild_shape",
        ],
    },
    "Monk": {
        "array": (12, 15, 13, 10, 14, 8),
        "hit_die": 8,
        "ac": 15,
        "saves": ["strength", "dexterity"],
        "skills": ["Acrobatics", "Stealth"],
        "equipment": ["shortsword", "dart (10)"],
        "actions": [
            "weapon_attack",
            "flurry_of_blows",
            "dodge",
            "patient_defense",
            "step_of_the_wind",
        ],
    },
    "Bard": {
        "array": (8, 14, 12, 10, 13, 15),
        "hit_die": 8,
        "ac": 13,
        "saves": ["dexterity", "charisma"],
        "skills": ["Persuasion", "Performance", "Insight"],
        "equipment": ["dagger (2)", "leather armor", "lute", "healing potion"],
        "actions": [
            "weapon_attack",
            "bardic_inspiration",
        ],
    },
}

SKILL_ABILITIES = {
    "Athletics": "strength",
    "Acrobatics": "dexterity",
    "Sleight of Hand": "dexterity",
    "Stealth": "dexterity",
    "Arcana": "intelligence",
    "History": "intelligence",
    "Investigation": "intelligence",
    "Nature": "intelligence",
    "Religion": "intelligence",
    "Animal Handling": "wisdom",
    "Insight": "wisdom",
    "Medicine": "wisdom",
    "Perception": "wisdom",
    "Survival": "wisdom",
    "Deception": "charisma",
    "Intimidation": "charisma",
    "Performance": "charisma",
    "Persuasion": "charisma",
}

ENEMIES: dict[str, dict[str, Any]] = {
    "bandit": {
        "name": "Bandit",
        "hp": 11,
        "ac": 12,
        "attack": 3,
        "damage": "1d6+1",
        "lane": "front",
    },
    "goblin": {"name": "Goblin", "hp": 7, "ac": 15, "attack": 4, "damage": "1d6+2", "lane": "back"},
    "wolf": {"name": "Wolf", "hp": 11, "ac": 13, "attack": 4, "damage": "2d4+2", "lane": "front"},
    "skeleton": {
        "name": "Skeleton",
        "hp": 13,
        "ac": 13,
        "attack": 4,
        "damage": "1d6+2",
        "lane": "front",
    },
    "cultist": {
        "name": "Cultist",
        "hp": 9,
        "ac": 12,
        "attack": 3,
        "damage": "1d6+1",
        "lane": "front",
    },
    "ogre": {"name": "Ogre", "hp": 59, "ac": 11, "attack": 6, "damage": "2d8+4", "lane": "front"},
    # Stats follow the D&D 5e SRD creatures of the same name, simplified to one attack.
    "guard": {"name": "Guard", "hp": 11, "ac": 16, "attack": 3, "damage": "1d6+1", "lane": "front"},
    "kobold": {"name": "Kobold", "hp": 5, "ac": 12, "attack": 4, "damage": "1d4+2", "lane": "back"},
    "orc": {"name": "Orc", "hp": 15, "ac": 13, "attack": 5, "damage": "1d12+3", "lane": "front"},
    "zombie": {
        "name": "Zombie",
        "hp": 22,
        "ac": 8,
        "attack": 3,
        "damage": "1d6+1",
        "lane": "front",
    },
    "specter": {
        "name": "Specter",
        "hp": 22,
        "ac": 12,
        "attack": 4,
        "damage": "3d6",
        "lane": "front",
    },
    "shadow": {
        "name": "Shadow",
        "hp": 16,
        "ac": 12,
        "attack": 4,
        "damage": "2d6+2",
        "lane": "front",
    },
    "brown_bear": {
        "name": "Brown Bear",
        "hp": 34,
        "ac": 11,
        "attack": 6,
        "damage": "1d8+4",
        "lane": "front",
        "attacks": 2,
    },
    "boar": {"name": "Boar", "hp": 11, "ac": 11, "attack": 3, "damage": "1d6+1", "lane": "front"},
    "lizardfolk": {
        "name": "Lizardfolk",
        "hp": 22,
        "ac": 15,
        "attack": 4,
        "damage": "1d6+2",
        "lane": "front",
    },
    "hell_hound": {
        "name": "Hell Hound",
        "hp": 45,
        "ac": 15,
        "attack": 5,
        "damage": "1d8+3",
        "lane": "front",
    },
    "manticore": {
        "name": "Manticore",
        "hp": 68,
        "ac": 14,
        "attack": 5,
        "damage": "1d8+3",
        "lane": "back",
        "attacks": 3,
    },
    "wyvern": {
        "name": "Wyvern",
        "hp": 110,
        "ac": 13,
        "attack": 7,
        "damage": "2d6+4",
        "lane": "front",
        "attacks": 2,
    },
    "gelatinous_cube": {
        "name": "Gelatinous Cube",
        "hp": 84,
        "ac": 6,
        "attack": 4,
        "damage": "3d6",
        "lane": "front",
    },
    "basilisk": {
        "name": "Basilisk",
        "hp": 52,
        "ac": 15,
        "attack": 5,
        "damage": "2d6+3",
        "lane": "front",
    },
    "giant_scorpion": {
        "name": "Giant Scorpion",
        "hp": 52,
        "ac": 15,
        "attack": 4,
        "damage": "1d8+2",
        "lane": "front",
        "attacks": 3,
    },
    "giant_spider": {
        "name": "Giant Spider",
        "hp": 26,
        "ac": 14,
        "attack": 5,
        "damage": "1d8+3",
        "lane": "front",
    },
    "bugbear": {
        "name": "Bugbear",
        "hp": 27,
        "ac": 16,
        "attack": 4,
        "damage": "2d8+2",
        "lane": "front",
    },
    "giant_rat": {
        "name": "Giant Rat",
        "hp": 7,
        "ac": 12,
        "attack": 4,
        "damage": "1d4+2",
        "lane": "front",
    },
    "hobgoblin": {
        "name": "Hobgoblin",
        "hp": 11,
        "ac": 18,
        "attack": 3,
        "damage": "1d8+1",
        "lane": "front",
    },
    "dire_wolf": {
        "name": "Dire Wolf",
        "hp": 37,
        "ac": 14,
        "attack": 5,
        "damage": "2d6+3",
        "lane": "front",
    },
    "thug": {"name": "Thug", "hp": 32, "ac": 11, "attack": 4, "damage": "1d6+2", "lane": "front"},
    # Tougher foes for parties of level 5 and up.
    "owlbear": {
        "name": "Owlbear",
        "hp": 59,
        "ac": 13,
        "attack": 7,
        "damage": "2d6+5",
        "lane": "front",
        "attacks": 2,
    },
    "young_white_dragon": {
        "name": "Young White Dragon",
        "hp": 133,
        "ac": 17,
        "attack": 7,
        "damage": "2d10+4",
        "lane": "front",
        "attacks": 2,
    },
    "young_blue_dragon": {
        "name": "Young Blue Dragon",
        "hp": 152,
        "ac": 18,
        "attack": 9,
        "damage": "2d10+5",
        "lane": "front",
        "attacks": 2,
    },
    "young_green_dragon": {
        "name": "Young Green Dragon",
        "hp": 136,
        "ac": 18,
        "attack": 7,
        "damage": "2d10+4",
        "lane": "front",
        "attacks": 2,
    },
    "young_black_dragon": {
        "name": "Young Black Dragon",
        "hp": 127,
        "ac": 18,
        "attack": 7,
        "damage": "2d10+4",
        "lane": "front",
        "attacks": 2,
    },
    "werewolf": {
        "name": "Werewolf",
        "hp": 58,
        "ac": 12,
        "attack": 4,
        "damage": "1d8+2",
        "lane": "front",
        "attacks": 2,
    },
    "vampire_spawn": {
        "name": "Vampire Spawn",
        "hp": 82,
        "ac": 15,
        "attack": 6,
        "damage": "2d4+3",
        "lane": "front",
        "attacks": 2,
    },
    "bandit_captain": {
        "name": "Bandit Captain",
        "hp": 65,
        "ac": 15,
        "attack": 5,
        "damage": "1d6+3",
        "lane": "front",
        "attacks": 3,
    },
    "ettin": {
        "name": "Ettin",
        "hp": 85,
        "ac": 12,
        "attack": 7,
        "damage": "2d8+5",
        "lane": "front",
        "attacks": 2,
    },
    "mage": {"name": "Mage", "hp": 40, "ac": 12, "attack": 6, "damage": "2d10", "lane": "back"},
    "priest": {"name": "Priest", "hp": 27, "ac": 13, "attack": 2, "damage": "1d6", "lane": "back"},
    "gnoll": {"name": "Gnoll", "hp": 22, "ac": 15, "attack": 4, "damage": "1d8+2", "lane": "front"},
    "ghoul": {"name": "Ghoul", "hp": 22, "ac": 12, "attack": 4, "damage": "2d6+2", "lane": "front"},
    "harpy": {"name": "Harpy", "hp": 38, "ac": 11, "attack": 3, "damage": "2d4+1", "lane": "back"},
    "veteran": {
        "name": "Veteran",
        "hp": 58,
        "ac": 17,
        "attack": 5,
        "damage": "1d8+3",
        "lane": "front",
        "attacks": 2,
    },
    "gargoyle": {
        "name": "Gargoyle",
        "hp": 52,
        "ac": 15,
        "attack": 4,
        "damage": "1d6+2",
        "lane": "front",
        "attacks": 2,
    },
    "mimic": {"name": "Mimic", "hp": 58, "ac": 12, "attack": 5, "damage": "1d8+3", "lane": "front"},
    "minotaur": {
        "name": "Minotaur",
        "hp": 76,
        "ac": 14,
        "attack": 6,
        "damage": "2d12+4",
        "lane": "front",
    },
    "wight": {
        "name": "Wight",
        "hp": 45,
        "ac": 14,
        "attack": 4,
        "damage": "1d8+2",
        "lane": "front",
        "attacks": 2,
    },
    "troll": {
        "name": "Troll",
        "hp": 84,
        "ac": 15,
        "attack": 7,
        "damage": "2d6+2",
        "lane": "front",
        "attacks": 3,
    },
    "hill_giant": {
        "name": "Hill Giant",
        "hp": 105,
        "ac": 13,
        "attack": 8,
        "damage": "3d8+5",
        "lane": "front",
        "attacks": 2,
    },
    "young_dragon": {
        "name": "Young Dragon",
        "hp": 136,
        "ac": 18,
        "attack": 7,
        "damage": "2d10+4",
        "lane": "front",
        "attacks": 2,
    },
    "fire_giant": {
        "name": "Fire Giant",
        "hp": 162,
        "ac": 18,
        "attack": 11,
        "damage": "6d6+7",
        "lane": "front",
        "attacks": 2,
    },
    "adult_dragon": {
        "name": "Adult Red Dragon",
        "hp": 256,
        "ac": 19,
        "attack": 14,
        "damage": "2d10+8",
        "lane": "front",
        "attacks": 3,
    },
}

# What each template stands for, so the referee picks the closest one.
ENEMY_GUIDE: dict[str, str] = {
    "bandit": "bandits, brigands, pirates, ordinary armed humans",
    "thug": "tough brawlers, enforcers, Redbrand ruffians",
    "guard": "watchmen, soldiers, sentries, town guards",
    "cultist": "cultists, acolytes, fanatics",
    "werewolf": "werewolves and other lycanthropes",
    "vampire_spawn": "vampire spawn, lesser vampires (their bite heals them)",
    "bandit_captain": "bandit captains, brigand leaders, pirate captains",
    "ettin": "ettins, two-headed giants (never caught off guard)",
    "mage": "mages, evil wizards, sorcerers, necromancers (opens with a fireball)",
    "priest": "priests, dark clerics (heal their allies)",
    "goblin": "goblins",
    "hobgoblin": "hobgoblins, disciplined goblinoid soldiers",
    "bugbear": "bugbears, big ambushing goblinoids",
    "kobold": "kobolds, small trap-loving reptilian folk",
    "orc": "orcs, savage raiders",
    "wolf": "wolves, wild dogs",
    "dire_wolf": "dire wolves, huge wolves, worgs",
    "giant_rat": "giant rats, swarms of vermin",
    "giant_spider": "giant spiders",
    "specter": "specters and wailing spirits (drain life; weapons do half)",
    "shadow": "shadows, living darkness (a chilling touch)",
    "brown_bear": "bears of any kind",
    "boar": "boars and wild pigs (charge)",
    "lizardfolk": "lizardfolk",
    "hell_hound": "hell hounds and fire hounds (fiery breath)",
    "manticore": "manticores (hurl tail spikes from range)",
    "wyvern": "wyverns (poison sting)",
    "gelatinous_cube": "gelatinous cubes and similar oozes (engulf what they hit)",
    "basilisk": "basilisks (a gaze that turns flesh to stone)",
    "giant_scorpion": "giant scorpions (poison sting)",
    "skeleton": "skeletons, animated bones",
    "zombie": "zombies, walking dead",
    "ogre": "ogres, brutes",
    "owlbear": "owlbears, savage beasts",
    "wight": "wights, life-draining undead warriors",
    "ghoul": "ghouls, corpse-eaters (claws can paralyse)",
    "gnoll": "gnolls, hyena-headed raiders",
    "harpy": "harpies, winged screeching hunters",
    "veteran": "veterans, mercenary captains, seasoned warriors",
    "gargoyle": "gargoyles, living stone statues",
    "mimic": "mimics, things posing as chests or doors",
    "minotaur": "minotaurs, bull-headed labyrinth brutes",
    "troll": "trolls",
    "hill_giant": "hill giants, and any other kind of giant",
    "young_dragon": "red dragons, and any dragon, wyrm or drake of unknown colour (fire breath)",
    "fire_giant": "fire giants: huge smiths and warlords in plate (for heroes past level 10)",
    "adult_dragon": "adult or ancient dragons, great wyrms (fire breath; only for heroes past level 10)",
    "young_white_dragon": "white or frost dragons (cold breath over the whole party)",
    "young_blue_dragon": "blue dragons (a line of lightning down the front rank)",
    "young_green_dragon": "green dragons (poison breath; it lingers as poison)",
    "young_black_dragon": "black dragons (a line of acid down the front rank)",
}

# The rows above are the older book's. These are the 2024 stat blocks.
for _key, _page in OLDER.items():
    _row = ENEMIES[_key]
    _row.update({name: _page[name] for name in ("hp", "ac", "attack", "damage")})
    _row.pop("attacks", None)
    if _page["attacks"] > 1:
        _row["attacks"] = _page["attacks"]

# The monster pack (monsters.py) fills in the rest.
ENEMIES.update(
    {
        key: {
            "name": monster.name,
            "hp": monster.hp,
            "ac": monster.ac,
            "attack": monster.attack,
            "damage": monster.damage,
            "lane": monster.lane,
            **({"attacks": monster.attacks} if monster.attacks > 1 else {}),
        }
        for key, monster in MONSTERS.items()
    }
)
ENEMY_GUIDE.update({key: monster.guide for key, monster in MONSTERS.items() if monster.guide})

# Engine-owned action definitions. The model may describe these effects but never changes them.
COMBAT_ACTIONS: dict[str, dict[str, Any]] = {
    "weapon_attack": {
        "label": "Weapon Attack",
        "kind": "attack",
        "target": "enemy",
        "damage": "1d8+2",
    },
    "move_lane": {
        "label": "Change Lane",
        "kind": "move",
        "target": "none",
        "blurb": "Front or back lane; leaving the front draws a parting swing",
    },
    "dodge": {
        "label": "Dodge",
        "kind": "condition",
        "target": "self",
        "condition": "dodging",
        "blurb": "Harder to hit until your next turn",
    },
    "shove": {
        "label": "Shove",
        "kind": "shove",
        "target": "enemy",
        "blurb": "Athletics: knock it prone",
    },
    "grapple": {
        "label": "Grapple",
        "kind": "grapple",
        "target": "enemy",
        "blurb": "Athletics: hold it so it can't run",
    },
    "disengage": {
        "label": "Disengage",
        "kind": "move",
        "target": "none",
        "blurb": "Back out of the front line, no parting swing",
    },
    "hide": {
        "label": "Hide",
        "kind": "hide",
        "target": "none",
        "blurb": "Stealth: your next attack strikes from hiding",
    },
    "improvise": {
        "label": "Try Anything",
        "kind": "improvise",
        "target": "none",
        "blurb": "In your own words: a trick, a trap, an offer. The GM picks the check",
    },
    "demand_surrender": {
        "label": "Demand Surrender",
        "kind": "intimidate",
        "target": "none",
        "blurb": "Intimidation: with the fight turning, cow the rest into giving up",
    },
    "surrender": {
        "label": "Surrender",
        "kind": "surrender",
        "target": "none",
        "blurb": "Throw down your weapons and be taken captive, unhurt",
    },
    "help": {
        "label": "Help",
        "kind": "help",
        "target": "enemy",
        "blurb": "Your companion's next attack on it has advantage",
    },
    "study": {
        "label": "Study",
        "kind": "study",
        "target": "enemy",
        "range": "any",
        "blurb": "Knowledge check: learn what it can do",
    },
    "offhand_attack": {"label": "Off-hand Attack", "kind": "attack", "target": "enemy"},
    "drink_potion": {
        "label": "Drink Healing Potion",
        "kind": "heal",
        "target": "self",
        "effect": "2d4+2",
        "item": "healing potion",
    },
    "drink_greater_potion": {
        "label": "Drink Greater Healing Potion",
        "kind": "heal",
        "target": "self",
        "effect": "4d4+4",
        "item": "potion of greater healing",
    },
    "drink_superior_potion": {
        "label": "Drink Superior Healing Potion",
        "kind": "heal",
        "target": "self",
        "effect": "8d4+8",
        "item": "potion of superior healing",
    },
    "drink_supreme_potion": {
        "label": "Drink Supreme Healing Potion",
        "kind": "heal",
        "target": "self",
        "effect": "10d4+20",
        "item": "potion of supreme healing",
    },
    "pole_strike": {
        "label": "Pole Strike",
        "kind": "attack",
        "target": "enemy",
        "damage": "1d4",
        "blurb": "Polearm Master: the other end of the weapon",
    },
    "poison_blade": {
        "label": "Poison Your Weapon",
        "kind": "condition",
        "target": "self",
        "condition": "envenomed",
        "blurb": "Your next weapon hit adds 2d8 poison and poisons the foe unless it makes a "
        "Constitution save",
    },
    "speedy_recovery": {
        "label": "Catch Your Breath",
        "kind": "heal",
        "target": "self",
        "effect": "1d8",
        "blurb": "Durable: spend a hit die to recover HP",
    },
    # Any other potion or oil: which one is in the roll's context (game/elixirs.py).
    "quaff": {"label": "Drink a Potion", "kind": "elixir", "target": "self"},
    "venom_blade": {"label": "Poison the Blade", "kind": "venom", "target": "self"},
    "venom_powder": {"label": "Blow a Powder", "kind": "venom", "target": "enemy"},
    "throw_acid": {
        "label": "Throw Acid",
        "kind": "auto_damage",
        "target": "enemy",
        "damage": "2d6",
        "range": "any",
        "blurb": "The vial bursts over one foe",
    },
    "throw_alchemists_fire": {
        "label": "Throw Alchemist's Fire",
        "kind": "auto_damage",
        "target": "enemy",
        "damage": "1d4",
        "range": "any",
        "blurb": "Sticky fire that burns the foe again on each of its turns",
    },
    "throw_holy_water": {
        "label": "Throw Holy Water",
        "kind": "auto_damage",
        "target": "enemy",
        "damage": "2d8",
        "range": "any",
        "blurb": "Sears fiends and the undead",
    },
    "throw_oil": {
        "label": "Throw Oil",
        "kind": "condition",
        "target": "enemy",
        "condition": "oiled",
        "range": "any",
        "save": True,
        "blurb": "Soaks one foe: the next fire that touches it burns for 5 more",
    },
    "throw_net": {
        "label": "Throw a Net",
        "kind": "condition",
        "target": "enemy",
        "condition": "restrained",
        "range": "any",
        "save": True,
        "blurb": "Catches one foe that isn't huge until it tears free",
    },
    "spill_ball_bearings": {
        "label": "Spill Ball Bearings",
        "kind": "condition",
        "target": "enemies",
        "condition": "prone",
        "save": True,
        "blurb": "Every foe in the front line that fails its save falls",
    },
    "coat_with_poison": {
        "label": "Poison the Blade (1d4)",
        "kind": "condition",
        "target": "self",
        "condition": "coated",
        "blurb": "Your next hit with a weapon that cuts or stabs does 1d4 poison more",
    },
    "flee": {
        "label": "Attempt to Flee",
        "kind": "check",
        "target": "none",
        "blurb": "A check to get away from the fight",
    },
    "second_wind": {
        "label": "Second Wind",
        "kind": "heal",
        "target": "self",
        "effect": "1d10",
        "uses": 1,
    },
    "reckless_attack": {
        "label": "Reckless Attack",
        "kind": "attack",
        "target": "enemy",
        "damage": "1d8+2",
        "min_level": 2,
    },
    "innate_sorcery": {
        "label": "Innate Sorcery",
        "kind": "condition",
        "target": "self",
        "condition": "innate_sorcery",
        "uses": 2,
        "blurb": "Your spell attacks have advantage for the rest of the fight",
    },
    "rage": {
        "label": "Rage",
        "kind": "condition",
        "target": "self",
        "condition": "raging",
        "uses": 2,
        "blurb": "Your weapon hits harder, and blows from weapons, claws and fangs do half, for the "
        "fight",
    },
    "lay_on_hands": {
        "label": "Lay on Hands",
        "kind": "heal",
        "target": "ally",
        "effect": "1d10",
        "uses": 1,
    },
    "breath_weapon": {
        "label": "Breath Weapon",
        "kind": "area_damage",
        "target": "enemy",
        "damage": "1d10",
        "range": "any",
    },
    "flurry_of_blows": {
        "label": "Flurry of Blows",
        "kind": "attack",
        "target": "enemy",
        "damage": "2d6+3",
        "min_level": 2,
        "uses": 2,
    },
    "wild_shape": {
        "label": "Wild Shape",
        "kind": "condition",
        "target": "self",
        "condition": "wild_shape",
        "min_level": 2,
        "uses": 2,
        "blurb": "Fight as a beast: its hide and claws, your own HP, and temporary HP on top",
    },
    "turn_undead": {
        "label": "Turn Undead",
        "kind": "turn_undead",
        "target": "none",
        "min_level": 2,
        "uses": 1,
        "blurb": "Channel Divinity: the undead make a Wisdom save or flee",
    },
    "divine_spark": {
        "label": "Divine Spark",
        "kind": "heal",
        "target": "ally",
        "effect": "1d8+3",
        "min_level": 2,
        "uses": 1,
        "uses_pool": "turn_undead",  # one of the cleric's Channel Divinity uses
        "range": "any",
        "blurb": "Channel Divinity: heal an ally 1d8 + your Wisdom (2d8 from level 7)",
    },
    "action_surge": {
        "label": "Action Surge",
        "kind": "condition",
        "target": "self",
        "condition": "surging",
        "min_level": 2,
        "uses": 1,
        "blurb": "Two actions this turn instead of one",
    },
    "sneak_attack": {
        "label": "Sneak Attack",
        "kind": "attack",
        "target": "enemy",
        "damage": "2d6",
        "min_level": 1,
    },
    "cunning_trip": {
        "label": "Cunning Strike: Trip",
        "kind": "attack",
        "target": "enemy",
        "damage": "1d6",
        "min_level": 5,
        "blurb": "Sneak Attack with 1d6 less; the foe makes a Dex save or falls prone",
    },
    "cunning_withdraw": {
        "label": "Cunning Strike: Withdraw",
        "kind": "attack",
        "target": "enemy",
        "damage": "1d6",
        "min_level": 5,
        "blurb": "Sneak Attack with 1d6 less, then slip back to the back lane with no parting swing",
    },
    "cunning_poison": {
        "label": "Cunning Strike: Poison",
        "kind": "attack",
        "target": "enemy",
        "damage": "1d6",
        "min_level": 5,
        "blurb": "Sneak Attack with 1d6 less; the foe makes a Con save or is poisoned (needs a poisoner's kit)",
    },
    "cunning_action": {"label": "Cunning Action", "kind": "move", "target": "none", "min_level": 2},
    "steady_aim": {
        "label": "Steady Aim",
        "kind": "condition",
        "target": "self",
        "condition": "steady",
        "min_level": 3,
        "blurb": "Advantage on your next attack",
    },
    "cunning_hide": {
        "label": "Hide (Cunning Action)",
        "kind": "hide",
        "target": "none",
        "min_level": 2,
    },
    "patient_defense": {
        "label": "Patient Defense",
        "kind": "condition",
        "target": "self",
        "condition": "dodging",
        "min_level": 2,
        "blurb": "Dodge: attacks against you have disadvantage until your next turn",
    },
    "step_of_the_wind": {
        "label": "Step of the Wind",
        "kind": "move",
        "target": "none",
        "min_level": 2,
    },
    "bardic_inspiration": {
        "label": "Bardic Inspiration",
        "kind": "condition",
        "target": "ally",
        "condition": "inspired",
        "uses": 2,
        "blurb": "A friend gets a die to add when a roll falls short",
    },
    # Mystic Arcanum: a warlock's great spells, cast once a long rest without a pact slot.
    "death_save": {"label": "Death Save", "kind": "death_save", "target": "self"},
}
COMBAT_ACTIONS.update(spell_actions())
COMBAT_ACTIONS.update(move_actions())

# Paths that teach magic to a class without any: they cast by tables of their own.
THIRD_CASTERS = {"eldritch_knight": "Eldritch Knight", "arcane_trickster": "Arcane Trickster"}


def magic_class(character_class: str, path: str | None) -> str:
    """Whose spell tables this hero uses: their class's, or their path's."""
    return THIRD_CASTERS.get(path or "", character_class)


def magic_of(character: Any) -> str:
    try:
        path = json.loads(character.resources_json or "{}").get("subclass")
    except (TypeError, ValueError):
        path = None
    return magic_class(character.character_class, path)


def spell_slots(character_class: str, level: int) -> dict[str, int]:
    # Player's Handbook spell slot tables, levels 1 to 20.
    if character_class == "Warlock":
        # Pact magic: few slots, always of the highest level the warlock can cast.
        count = 1 if level == 1 else 2 if level < 11 else 3 if level < 17 else 4
        slot_level = 1 if level == 1 else min(5, (level + 1) // 2)
        return {str(slot_level): count}
    if character_class in {"Cleric", "Wizard", "Bard", "Sorcerer", "Druid"}:
        rows = {
            1: (2,),
            2: (3,),
            3: (4, 2),
            4: (4, 3),
            5: (4, 3, 2),
            6: (4, 3, 3),
            7: (4, 3, 3, 1),
            8: (4, 3, 3, 2),
            9: (4, 3, 3, 3, 1),
            10: (4, 3, 3, 3, 2),
            11: (4, 3, 3, 3, 2, 1),
            12: (4, 3, 3, 3, 2, 1),
            13: (4, 3, 3, 3, 2, 1, 1),
            14: (4, 3, 3, 3, 2, 1, 1),
            15: (4, 3, 3, 3, 2, 1, 1, 1),
            16: (4, 3, 3, 3, 2, 1, 1, 1),
            17: (4, 3, 3, 3, 2, 1, 1, 1, 1),
            18: (4, 3, 3, 3, 3, 1, 1, 1, 1),
            19: (4, 3, 3, 3, 3, 2, 1, 1, 1),
            20: (4, 3, 3, 3, 3, 2, 2, 1, 1),
        }
    elif character_class in {"Ranger", "Paladin"}:
        # 2024 half casters cast from level 1.
        rows = {
            1: (2,),
            2: (2,),
            3: (3,),
            4: (3,),
            5: (4, 2),
            6: (4, 2),
            7: (4, 3),
            8: (4, 3),
            9: (4, 3, 2),
            10: (4, 3, 2),
            11: (4, 3, 3),
            12: (4, 3, 3),
            13: (4, 3, 3, 1),
            14: (4, 3, 3, 1),
            15: (4, 3, 3, 2),
            16: (4, 3, 3, 2),
            17: (4, 3, 3, 3, 1),
            18: (4, 3, 3, 3, 1),
            19: (4, 3, 3, 3, 2),
            20: (4, 3, 3, 3, 2),
        }
    elif character_class in THIRD_CASTERS.values():
        rows = {
            1: (0,), 3: (2,), 4: (3,), 7: (4, 2), 10: (4, 3), 13: (4, 3, 2), 16: (4, 3, 3),
            19: (4, 3, 3, 1),
        }  # fmt: skip
        row = rows[max(at for at in rows if at <= max(1, level))]
        return {str(index): value for index, value in enumerate(row, 1) if value}
    else:
        return {}
    row = rows[min(max(level, min(rows)), max(rows))]
    return {str(index): value for index, value in enumerate(row, 1) if value}


def slot_for(slots: dict[str, int], spell_level: str) -> str | None:
    """The lowest free slot that can cast a spell of this level (a higher one if need be)."""
    usable = sorted(
        int(key) for key, left in slots.items() if int(key) >= int(spell_level) and left > 0
    )
    return str(usable[0]) if usable else None


LAY_ON_HANDS_PER_LEVEL = 5


# Limited-use features that grow with level (2024 Player's Handbook): (from level, uses).
USES_BY_LEVEL: dict[str, tuple[tuple[int, int], ...]] = {
    "rage": ((1, 2), (3, 3), (6, 4), (12, 5), (17, 6)),
    "second_wind": ((1, 2), (4, 3), (10, 4)),
    "action_surge": ((1, 1), (17, 2)),
    "turn_undead": ((1, 1), (2, 2), (6, 3), (18, 4)),
    "wild_shape": ((1, 2), (6, 3), (17, 4)),
}


def uses_at(action_id: str, level: int, charisma: int | None = None) -> int | None:
    """How many uses a limited feature has at this level, or None if it has no count.

    Bardic Inspiration is the bard's Charisma modifier (at least 1) when the score is given."""
    if action_id == "bardic_inspiration" and charisma is not None:
        return max(1, ability_modifier(charisma))
    if action_id == "lay_on_hands":
        return LAY_ON_HANDS_PER_LEVEL * level  # a pool of hit points, not a count of uses
    if action_id == "flurry_of_blows":
        return max(2, level)  # paid from Focus Points, one per monk level
    if COMBAT_ACTIONS.get(action_id, {}).get("uses_pool"):
        return None  # draws on another feature's uses
    steps = USES_BY_LEVEL.get(action_id)
    if steps:
        return max(uses for start, uses in steps if level >= start)
    uses = COMBAT_ACTIONS.get(action_id, {}).get("uses")
    return int(uses) if uses else None


def normalise_resources(character_class: str, level: int, stored: dict[str, Any]) -> dict[str, Any]:
    resources = dict(stored)
    maximum_slots = spell_slots(
        magic_class(character_class, str(stored.get("subclass") or "")), level
    )
    slots = dict(resources.get("spell_slots", maximum_slots))
    resources["spell_slots"] = {
        key: max(0, min(int(slots.get(key, value)), value)) for key, value in maximum_slots.items()
    }
    resources.setdefault("class_uses", {})
    resources["class_uses"].pop("superiority", None)  # older saves: it's counted in path_pools now
    for action_id in CLASSES[character_class]["actions"]:
        uses = uses_at(action_id, level)
        if uses:
            resources["class_uses"].setdefault(action_id, uses)
    return resources


ATTACK_ABILITY = {
    "Fighter": "strength",
    "Barbarian": "strength",
    "Paladin": "strength",
    "Rogue": "dexterity",
    "Ranger": "dexterity",
    "Monk": "dexterity",
    "Bard": "charisma",
    "Sorcerer": "charisma",
    "Warlock": "charisma",
    "Cleric": "wisdom",
    "Druid": "wisdom",
    "Wizard": "intelligence",
}


def attack_ability(character_class: str) -> str:
    """The ability a class fights and casts with."""
    return ATTACK_ABILITY.get(character_class, "strength")


def ability_modifier(score: int) -> int:
    return (score - 10) // 2


def proficiency_bonus(level: int) -> int:
    return (max(1, level) - 1) // 4 + 2


def usual_raises(character_class: str, among: Sequence[str] = ABILITIES) -> dict[str, int]:
    """+2 and +1 where the class needs them most, among the abilities a background offers."""
    array = CLASSES.get(character_class, CLASSES["Fighter"])["array"]
    worth = dict(zip(ABILITIES, array, strict=True))
    best = sorted(among, key=lambda ability: -worth[ability])
    return {best[0]: 2, best[1]: 1}


def build_hero_sheet(
    ancestry: str,
    character_class: str,
    scores: dict[str, int] | None = None,
    *,
    raises: dict[str, int] | None = None,
) -> dict[str, Any]:
    """A level 1 hero. `raises` is what their background adds to their scores: 2 and 1 to what
    their class needs most when nothing was chosen."""
    ancestry_data = ANCESTRIES.get(ancestry, ANCESTRIES["Human"])
    class_data = CLASSES.get(character_class, CLASSES["Fighter"])
    base = (
        dict(zip(ABILITIES, class_data["array"], strict=True))
        if scores is None
        else {ability: int(scores.get(ability, 10)) for ability in ABILITIES}
    )
    lift = usual_raises(character_class) if raises is None else raises
    final = {
        ability: max(3, min(20, base[ability] + lift.get(ability, 0))) for ability in ABILITIES
    }
    hp = (
        class_data["hit_die"]
        + ability_modifier(final["constitution"])
        + ANCESTRY_HP_PER_LEVEL.get(ancestry, 0)
    )
    from dndllm26.game.goods import starting_pack

    primary = attack_ability(character_class)
    skills = list(dict.fromkeys([*class_data["skills"], *ANCESTRY_SKILLS.get(ancestry, ())]))
    return {
        **final,
        "level": 1,
        "max_hp": max(1, hp),
        "armor_class": _kit_armor_class(character_class, final, class_data),
        "speed": ancestry_data["speed"],
        "skills": skills,
        "saves": list(class_data["saves"]),
        "inventory": [
            *class_data["equipment"],
            *starting_pack(character_class),
            starting_coins(character_class),
        ],  # fmt: skip
        "spells": [],  # what a hero has ready comes from spell_lists, not from the sheet
        "resources": normalise_resources(
            character_class,
            1,
            {
                "hit_dice": 1,
                "primary_ability": primary,
                "class_actions": list(class_data["actions"]),
                **(
                    {
                        "class_uses": {
                            "bardic_inspiration": uses_at(
                                "bardic_inspiration", 1, final["charisma"]
                            )
                        }
                    }
                    if character_class == "Bard"
                    else {}
                ),
            },
        ),
    }


def _kit_armor_class(character_class: str, scores: dict[str, int], class_data: dict) -> int:
    """The AC the starting kit and these scores give, worked out the way the table does."""
    from dndllm26.db.models import Character
    from dndllm26.game.armor import armor_class_for

    body = Character(
        campaign_id=0, name="", role="protagonist", ancestry="", level=1,
        character_class=character_class, speed=30, max_hp=1, current_hp=1,
        armor_class=int(class_data["ac"]), inventory_json=json.dumps(list(class_data["equipment"])),
        **scores,
    )  # fmt: skip
    return armor_class_for(body)
