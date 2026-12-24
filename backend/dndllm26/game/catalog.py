from __future__ import annotations

from typing import Any
from dndllm26.game.inventory import starting_coins
from dndllm26.game.monsters import MONSTERS


ABILITIES = ("strength", "dexterity", "constitution", "intelligence", "wisdom", "charisma")
STANDARD_ARRAY = (15, 14, 13, 12, 10, 8)

ANCESTRIES: dict[str, dict[str, Any]] = {
    "Human": {"bonuses": {ability: 1 for ability in ABILITIES}, "speed": 30},
    "Elf": {"bonuses": {"dexterity": 2, "intelligence": 1}, "speed": 30},
    "Dwarf": {"bonuses": {"constitution": 2, "wisdom": 1}, "speed": 25},
    "Halfling": {"bonuses": {"dexterity": 2, "charisma": 1}, "speed": 25},
    "Half-Elf": {"bonuses": {"charisma": 2, "dexterity": 1, "constitution": 1}, "speed": 30},
    "Half-Orc": {"bonuses": {"strength": 2, "constitution": 1}, "speed": 30},
    "Gnome": {"bonuses": {"intelligence": 2, "constitution": 1}, "speed": 25},
    "Tiefling": {"bonuses": {"charisma": 2, "intelligence": 1}, "speed": 30},
    "Dragonborn": {"bonuses": {"strength": 2, "charisma": 1}, "speed": 30},
}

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
            "sacred_flame",
            "turn_undead",
            "divine_spark",
            "cure_wounds",
            "healing_word",
            "guiding_bolt",
            "bless",
            "spiritual_weapon",
            "hold_person",
            "spirit_guardians",
            "guardian_of_faith",
            "mass_cure_wounds",
            "heal",
            "fire_storm",
        ],
    },
    "Wizard": {
        "array": (8, 14, 13, 15, 12, 10),
        "hit_die": 6,
        "ac": 12,
        "saves": ["intelligence", "wisdom"],
        "skills": ["Arcana", "Investigation"],
        "equipment": ["quarterstaff", "spellbook", "component pouch"],
        "actions": [
            "fire_bolt",
            "magic_missile",
            "shield",
            "mage_armor",
            "burning_hands",
            "sleep",
            "scorching_ray",
            "misty_step",
            "web",
            "hold_person",
            "fireball",
            "ice_storm",
            "cone_of_cold",
            "chain_lightning",
            "meteor_swarm",
        ],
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
            "hunters_mark",
            "cure_wounds",
            "hail_of_thorns",
            "spike_growth",
            "lightning_arrow",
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
        "actions": ["weapon_attack", "lay_on_hands", "divine_smite", "cure_wounds", "bless"],
    },
    "Sorcerer": {
        "array": (8, 13, 14, 10, 12, 15),
        "hit_die": 6,
        "ac": 12,
        "saves": ["constitution", "charisma"],
        "skills": ["Arcana", "Persuasion"],
        "equipment": ["light crossbow", "component pouch", "dagger (2)"],
        "actions": [
            "fire_bolt",
            "innate_sorcery",
            "magic_missile",
            "shield",
            "burning_hands",
            "scorching_ray",
            "fireball",
            "lightning_bolt",
            "cone_of_cold",
            "hold_person",
            "chain_lightning",
            "meteor_swarm",
        ],
    },
    "Warlock": {
        "array": (8, 13, 14, 10, 12, 15),
        "hit_die": 8,
        "ac": 13,
        "saves": ["wisdom", "charisma"],
        "skills": ["Arcana", "Deception"],
        "equipment": ["light crossbow", "leather armor", "arcane focus", "dagger (2)"],
        "actions": [
            "eldritch_blast",
            "hex",
            "dissonant_whispers",
            "shatter",
            "hold_person",
            "fireball",
            "circle_of_death",
            "finger_of_death",
        ],
    },
    "Druid": {
        "array": (10, 12, 14, 13, 15, 8),
        "hit_die": 8,
        "ac": 14,
        "saves": ["intelligence", "wisdom"],
        "skills": ["Nature", "Survival"],
        "equipment": ["quarterstaff", "leather armor", "wooden shield", "druidic focus"],
        "actions": [
            "produce_flame",
            "wild_shape",
            "cure_wounds",
            "healing_word",
            "thunderwave",
            "moonbeam",
            "call_lightning",
            "ice_storm",
            "mass_cure_wounds",
            "hold_person",
            "sunbeam",
            "heal",
            "fire_storm",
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
        "equipment": ["rapier", "leather armor", "lute", "healing potion"],
        "actions": [
            "weapon_attack",
            "vicious_mockery",
            "bardic_inspiration",
            "healing_word",
            "dissonant_whispers",
            "faerie_fire",
            "shatter",
            "hold_person",
            "hypnotic_pattern",
            "confusion",
            "mass_cure_wounds",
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
    "werewolf": "werewolves and other lycanthropes (only silver or magic bites deep)",
    "vampire_spawn": "vampire spawn, lesser vampires (radiant light stops their healing)",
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
    "specter": "specters and wailing spirits (drain life; ordinary weapons do half)",
    "shadow": "shadows, living darkness (a chilling touch; ordinary weapons do half)",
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

# Checked against the stat blocks (SRD 5.1): a whole turn deals what the book's turn does.
_BY_THE_BOOK: dict[str, dict[str, Any]] = {
    "thug": {"attacks": 2},
    "lizardfolk": {"attacks": 2},
    "harpy": {"damage": "2d4", "attacks": 2},
    "hell_hound": {"damage": "3d8+1"},  # the bite and its fire
    "basilisk": {"damage": "4d6+3"},  # the bite and its poison
    "brown_bear": {"damage": "1d10+4"},
    "mimic": {"damage": "2d8+3"},
    "troll": {"damage": "2d6+3"},
    "vampire_spawn": {"damage": "2d6+3"},
    "mage": {"ac": 15},  # with mage armor up
    "priest": {"attack": 5, "damage": "2d8"},
    "veteran": {"attacks": 3},
    "young_white_dragon": {"damage": "2d8+5", "attacks": 3},
    "young_black_dragon": {"damage": "2d8+5", "attacks": 3},
    "young_blue_dragon": {"damage": "3d6+5", "attacks": 3},
    "young_green_dragon": {"damage": "3d6+4", "attacks": 3},
    "young_dragon": {"hp": 178, "attack": 10, "damage": "3d6+5", "attacks": 3},
}
for _key, _stats in _BY_THE_BOOK.items():
    ENEMIES[_key].update(_stats)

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
ENEMY_GUIDE.update({key: monster.guide for key, monster in MONSTERS.items()})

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
    "hold_person": {
        "label": "Hold Person",
        "kind": "condition",
        "target": "enemy",
        "condition": "paralyzed",
        "save": True,
        "spell_level": 2,
        "min_level": 3,
        "range": "any",
    },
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
    },
    "lay_on_hands": {
        "label": "Lay on Hands",
        "kind": "heal",
        "target": "ally",
        "effect": "1d10",
        "uses": 1,
    },
    "divine_smite": {
        "label": "Divine Smite",
        "kind": "attack",
        "target": "enemy",
        "damage": "3d8+2",
        "spell_level": 1,
        "min_level": 2,
    },
    "eldritch_blast": {
        "label": "Eldritch Blast",
        "kind": "attack",
        "target": "enemy",
        "damage": "1d10",
        "range": "any",
    },
    "hex": {
        "label": "Hex",
        "kind": "condition",
        "target": "enemy",
        "condition": "marked",
        "spell_level": 1,
        "range": "any",
    },
    "produce_flame": {
        "label": "Produce Flame",
        "kind": "attack",
        "target": "enemy",
        "damage": "1d8",
        "range": "any",
    },
    "breath_weapon": {
        "label": "Breath Weapon",
        "kind": "area_damage",
        "target": "enemy",
        "damage": "1d10",
        "range": "any",
    },
    "thunderwave": {
        "label": "Thunderwave",
        "kind": "area_damage",
        "target": "enemy",
        "damage": "2d8",
        "spell_level": 1,
    },
    "moonbeam": {
        "label": "Moonbeam",
        "kind": "auto_damage",
        "target": "enemy",
        "damage": "2d10",
        "spell_level": 2,
        "range": "any",
    },
    "call_lightning": {
        "label": "Call Lightning",
        "kind": "auto_damage",
        "target": "enemy",
        "damage": "3d10",
        "spell_level": 3,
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
        "label": "Wild Shape (wolf)",
        "kind": "condition",
        "target": "self",
        "condition": "wild_shape",
        "min_level": 2,
        "uses": 2,
    },
    "turn_undead": {
        "label": "Turn Undead",
        "kind": "turn_undead",
        "target": "none",
        "min_level": 2,
        "uses": 1,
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
    "fey_presence": {
        "label": "Fey Presence",
        "kind": "condition",
        "target": "enemies",
        "condition": "hindered",
        "save": True,
        "uses": 1,
        "min_level": 3,
    },
    "steady_aim": {
        "label": "Steady Aim",
        "kind": "condition",
        "target": "self",
        "condition": "steady",
        "min_level": 3,
    },
    "cunning_hide": {
        "label": "Hide (Cunning Action)",
        "kind": "hide",
        "target": "none",
        "min_level": 2,
    },
    "sacred_flame": {
        "label": "Sacred Flame",
        "kind": "auto_damage",
        "target": "enemy",
        "damage": "1d8",
        "range": "any",
    },
    "cure_wounds": {
        "label": "Cure Wounds",
        "kind": "heal",
        "target": "ally",
        "effect": "1d8+3",
        "spell_level": 1,
    },
    "healing_word": {
        "label": "Healing Word",
        "kind": "heal",
        "target": "ally",
        "effect": "1d4+3",
        "spell_level": 1,
        "range": "any",
    },
    "guiding_bolt": {
        "label": "Guiding Bolt",
        "kind": "attack",
        "target": "enemy",
        "damage": "4d6",
        "spell_level": 1,
        "range": "any",
    },
    "bless": {
        "label": "Bless",
        "kind": "condition",
        "target": "party",
        "condition": "blessed",
        "spell_level": 1,
    },
    "fire_bolt": {
        "label": "Fire Bolt",
        "kind": "attack",
        "target": "enemy",
        "damage": "1d10",
        "range": "any",
    },
    "magic_missile": {
        "label": "Magic Missile",
        "kind": "auto_damage",
        "target": "enemy",
        "damage": "3d4+3",
        "spell_level": 1,
        "range": "any",
    },
    "shield": {
        "label": "Shield",
        "kind": "condition",
        "target": "self",
        "condition": "shielded",
        "spell_level": 1,
    },
    "mage_armor": {
        "label": "Mage Armor",
        "kind": "condition",
        "target": "self",
        "condition": "mage_armor",
        "spell_level": 1,
    },
    "burning_hands": {
        "label": "Burning Hands",
        "kind": "area_damage",
        "target": "enemy",
        "damage": "3d6",
        "spell_level": 1,
        "min_level": 2,
    },
    "sleep": {
        "label": "Sleep",
        "kind": "condition",
        "target": "enemy",
        "condition": "sleeping",
        "spell_level": 1,
    },
    "scorching_ray": {
        "label": "Scorching Ray",
        "kind": "attack",
        "target": "enemy",
        "damage": "6d6",
        "spell_level": 2,
        "min_level": 3,
        "range": "any",
    },
    "patient_defense": {
        "label": "Patient Defense",
        "kind": "condition",
        "target": "self",
        "condition": "dodging",
        "min_level": 2,
    },
    "step_of_the_wind": {
        "label": "Step of the Wind",
        "kind": "move",
        "target": "none",
        "min_level": 2,
    },
    "misty_step": {
        "label": "Misty Step",
        "kind": "move",
        "target": "none",
        "spell_level": 2,
        "min_level": 3,
    },
    "web": {
        "label": "Web",
        "kind": "condition",
        "target": "enemy",
        "condition": "restrained",
        "save": True,
        "spell_level": 2,
        "min_level": 3,
        "range": "any",
    },
    "spiritual_weapon": {
        "label": "Spiritual Weapon",
        "kind": "attack",
        "target": "enemy",
        "damage": "1d8+3",
        "spell_level": 2,
        "min_level": 3,
        "range": "any",
    },
    "spike_growth": {
        "label": "Spike Growth",
        "kind": "area_damage",
        "target": "enemy",
        "damage": "2d4",
        "spell_level": 2,
        "min_level": 5,
        "range": "any",
    },
    "spirit_guardians": {
        "label": "Spirit Guardians",
        "kind": "area_damage",
        "target": "enemy",
        "damage": "3d8",
        "spell_level": 3,
        "min_level": 5,
        "range": "any",
    },
    "lightning_bolt": {
        "label": "Lightning Bolt",
        "kind": "area_damage",
        "target": "enemy",
        "damage": "8d6",
        "spell_level": 3,
        "min_level": 5,
        "range": "any",
    },
    "hypnotic_pattern": {
        "label": "Hypnotic Pattern",
        "kind": "condition",
        "target": "enemies",
        "condition": "sleeping",
        "save": True,
        "spell_level": 3,
        "min_level": 5,
        "range": "any",
    },
    "fireball": {
        "label": "Fireball",
        "kind": "area_damage",
        "target": "enemy",
        "damage": "8d6",
        "spell_level": 3,
        "min_level": 5,
        "range": "any",
    },
    "hunters_mark": {
        "label": "Hunter's Mark",
        "kind": "condition",
        "target": "enemy",
        "condition": "marked",
        "spell_level": 1,
        "range": "any",
    },
    "hail_of_thorns": {
        "label": "Hail of Thorns",
        "kind": "attack",
        "target": "enemy",
        "damage": "2d8",
        "spell_level": 1,
        "min_level": 2,
        "range": "any",
    },
    "vicious_mockery": {
        "label": "Vicious Mockery",
        "kind": "auto_damage",
        "target": "enemy",
        "damage": "1d4",
        "condition": "hindered",
        "range": "any",
    },
    "bardic_inspiration": {
        "label": "Bardic Inspiration",
        "kind": "condition",
        "target": "ally",
        "condition": "inspired",
        "uses": 2,
    },
    "dissonant_whispers": {
        "label": "Dissonant Whispers",
        "kind": "attack",
        "target": "enemy",
        "damage": "3d6",
        "spell_level": 1,
        "range": "any",
    },
    "faerie_fire": {
        "label": "Faerie Fire",
        "kind": "condition",
        "target": "enemies",
        "condition": "exposed",
        "save": True,
        "spell_level": 1,
        "range": "any",
    },
    "shatter": {
        "label": "Shatter",
        "kind": "area_damage",
        "target": "enemy",
        "damage": "3d8",
        "spell_level": 2,
        "min_level": 3,
        "range": "any",
    },
    "lightning_arrow": {
        "label": "Lightning Arrow",
        "kind": "attack",
        "target": "enemy",
        "damage": "4d8",
        "spell_level": 3,
        "min_level": 9,
        "range": "any",
    },
    "ice_storm": {
        "label": "Ice Storm",
        "kind": "area_damage",
        "target": "enemy",
        "damage": "5d8",
        "spell_level": 4,
        "min_level": 7,
        "range": "any",
    },
    "guardian_of_faith": {
        "label": "Guardian of Faith",
        "kind": "auto_damage",
        "target": "enemy",
        "damage": "4d8",
        "spell_level": 4,
        "min_level": 7,
        "range": "any",
    },
    "confusion": {
        "label": "Confusion",
        "kind": "condition",
        "target": "enemies",
        "condition": "confused",
        "save": True,
        "spell_level": 4,
        "min_level": 7,
        "range": "any",
    },
    "cone_of_cold": {
        "label": "Cone of Cold",
        "kind": "area_damage",
        "target": "enemy",
        "damage": "8d8",
        "spell_level": 5,
        "min_level": 9,
    },
    "mass_cure_wounds": {
        "label": "Mass Cure Wounds",
        "kind": "heal",
        "target": "party",
        "effect": "3d8+3",
        "spell_level": 5,
        "min_level": 9,
    },
    "chain_lightning": {
        "label": "Chain Lightning",
        "kind": "area_damage",
        "target": "enemy",
        "damage": "10d8",
        "spell_level": 6,
        "min_level": 11,
        "range": "any",
    },
    "sunbeam": {
        "label": "Sunbeam",
        "kind": "area_damage",
        "target": "enemy",
        "damage": "6d8",
        "spell_level": 6,
        "min_level": 11,
        "range": "any",
    },
    "heal": {
        "label": "Heal",
        "kind": "heal",
        "target": "ally",
        "effect": "=70",
        "spell_level": 6,
        "min_level": 11,
    },
    "fire_storm": {
        "label": "Fire Storm",
        "kind": "area_damage",
        "target": "enemy",
        "damage": "7d10",
        "spell_level": 7,
        "min_level": 13,
        "range": "any",
    },
    "meteor_swarm": {
        "label": "Meteor Swarm",
        "kind": "area_damage",
        "target": "enemy",
        "damage": "40d6",
        "spell_level": 9,
        "min_level": 17,
        "range": "any",
    },
    # Mystic Arcanum: a warlock's great spells, cast once a long rest without a pact slot.
    "circle_of_death": {
        "label": "Circle of Death (Mystic Arcanum)",
        "kind": "area_damage",
        "target": "enemy",
        "damage": "8d6",
        "uses": 1,
        "min_level": 11,
        "range": "any",
    },
    "finger_of_death": {
        "label": "Finger of Death (Mystic Arcanum)",
        "kind": "auto_damage",
        "target": "enemy",
        "damage": "7d8+30",
        "uses": 1,
        "min_level": 13,
        "range": "any",
    },
    "death_save": {"label": "Death Save", "kind": "death_save", "target": "self"},
}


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
    maximum_slots = spell_slots(character_class, level)
    slots = dict(resources.get("spell_slots", maximum_slots))
    resources["spell_slots"] = {
        key: max(0, min(int(slots.get(key, value)), value)) for key, value in maximum_slots.items()
    }
    resources.setdefault("class_uses", {})
    from dndllm26.game.subclasses import SUBCLASS_ACTIONS

    extra = SUBCLASS_ACTIONS.get(str(resources.get("subclass") or ""), ())
    for action_id in (*CLASSES[character_class]["actions"], *extra):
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


def build_hero_sheet(
    ancestry: str,
    character_class: str,
    scores: dict[str, int] | None = None,
    *,
    apply_ancestry_bonuses: bool = True,
) -> dict[str, Any]:
    ancestry_data = ANCESTRIES.get(ancestry, ANCESTRIES["Human"])
    class_data = CLASSES.get(character_class, CLASSES["Fighter"])
    base = (
        dict(zip(ABILITIES, class_data["array"], strict=True))
        if scores is None
        else {ability: int(scores.get(ability, 10)) for ability in ABILITIES}
    )
    final = {
        ability: max(
            3,
            min(
                18,
                base[ability]
                + (ancestry_data["bonuses"].get(ability, 0) if apply_ancestry_bonuses else 0),
            ),
        )
        for ability in ABILITIES
    }
    hp = (
        class_data["hit_die"]
        + ability_modifier(final["constitution"])
        + ANCESTRY_HP_PER_LEVEL.get(ancestry, 0)
    )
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
        "inventory": [*class_data["equipment"], "rations (3)", starting_coins(character_class)],
        "spells": [
            action
            for action in class_data["actions"]
            if action
            not in {
                "weapon_attack",
                "sneak_attack",
                "cunning_trip",
                "cunning_withdraw",
                "cunning_poison",
                "cunning_action",
                "second_wind",
                "action_surge",
            }
        ],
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
    import json

    from dndllm26.db.models import Character
    from dndllm26.game.armor import armor_class_for

    body = Character(
        campaign_id=0, name="", role="protagonist", ancestry="", level=1,
        character_class=character_class, speed=30, max_hp=1, current_hp=1,
        armor_class=int(class_data["ac"]), inventory_json=json.dumps(list(class_data["equipment"])),
        **scores,
    )  # fmt: skip
    return armor_class_for(body)
