"""The monster pack: 65 more creatures from the SRD, each described once. Their numbers are the 2024
ones: book_2024.py has the pages that changed.

Every table that needs to know about a monster (stats, names, loot, fate, saves, traits...) is
filled from here, so a new monster is one entry. The older monsters keep their own rows in those
tables; their kinds and damage defences are here too.

Stats follow the SRD stat blocks, simplified to one kind of blow made `attacks` times, with the
blow's dice chosen so a full turn deals what the stat block's turn does.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Literal

from dndllm26.game.book_2024 import PACK, Sting

Kind = Literal[
    "beast", "construct", "dragon", "elemental", "fiend", "giant", "humanoid", "fey",
    "monstrosity", "ooze", "plant", "undead", "aberration",
]  # fmt: skip


@dataclass(frozen=True, slots=True)
class Monster:
    name: str
    hp: int
    ac: int
    attack: int
    damage: str
    saves: tuple[int, int, int, int, int, int]  # Str, Dex, Con, Int, Wis, Cha
    cost: int  # how much of the party's level budget it takes
    kind: Kind
    words: str  # names in the story that mean this monster (a regex, most specific first)
    guide: str  # what the referee picks it for
    plural: str
    trait: str  # what the party learns by meeting it
    attacks: int = 1
    lane: str = "front"
    fate: Literal["killed", "captured", "robbed"] = "killed"
    loot: tuple[str, str, int] | None = None
    people: bool = False  # carries coin like a person, may surrender, can be held
    great: bool = False  # a boss: may guard a magic item, and can't be shoved
    fearless: bool = False
    archer: bool = False  # hits past the front line
    pack: bool = False  # better with a packmate standing
    magic_resist: bool = False  # advantage on saves against spells
    legendary: int = 0  # Legendary Resistances a fight
    toxin: tuple[str, int, bool] | None = None  # extra poison dice, Con DC, half on a save
    poisons: int = 0  # Con DC or poisoned
    grabs: str = ""  # what it hits is restrained: "is caught in the crocodile's jaws"
    trips: int = 0  # Str DC or knocked prone
    charge: tuple[str, str] | None = None  # extra dice on its first hit, and how it reads
    gaze: tuple[int, str] | None = None  # Con DC or restrained (turning to stone)
    dread: int = 0  # Wis DC or frightened, once a fight
    drains: bool = False  # lowers maximum HP
    paralyses: int = 0  # Con DC or paralysed
    regenerates: tuple[int, str] | None = None  # HP a turn, and the condition that stops it
    latches: bool = False  # once it hits, it hangs on
    corrodes: bool = False  # eats metal armour: -1 AC this fight
    swarm: bool = False  # half damage once half its number is gone
    # dice, Dex DC, recharge on a d6 (None: once), how it reads, element, "front" or None
    blast: tuple[str, int, int | None, str, str, str | None] | None = None
    resists: tuple[str, ...] = ()
    immune: tuple[str, ...] = ()
    weak: tuple[str, ...] = ()
    rider: tuple[str, str] | None = None  # with every hit, no save: dice, element
    sting: Sting | None = None  # the same, but with one hit a turn, and some can be resisted
    sick: bool = False  # whoever it hits is poisoned until its next turn
    drops: bool = False  # whoever it hits falls prone, no save


_WEAPONS = ("bludgeoning", "piercing", "slashing")

MONSTERS: dict[str, Monster] = {
    # --- Level 1 to 2: vermin, beasts and small magic -------------------------------------
    "stirge": Monster(
        "Stirge", 2, 14, 5, "1d4+3", (-3, 3, 0, -4, -1, -2), 1, "monstrosity",
        r"stirges?", "stirges, giant bloodsucking mosquito-bats", "stirges",
        "Latches on and drinks: once it bites, it rarely misses the same victim again.",
        latches=True,
    ),
    "giant_centipede": Monster(
        "Giant Centipede", 4, 13, 4, "1d4+2", (-3, 2, 1, -5, -2, -4), 1, "beast",
        r"(?:giant )?centipedes?", "giant centipedes", "giant centipedes",
        "Its bite is weak but the venom isn't: a Constitution save (DC 11) or 3d6 poison.",
        toxin=("3d6", 11, False),
    ),
    "venomous_snake": Monster(
        "Venomous Snake", 11, 14, 6, "1d4+4", (0, 4, 1, -4, 0, -4), 1, "beast",
        r"(?:giant |venomous |poisonous )?(?:vipers?|cobras?|adders?|asps?)"
        r"|(?:venomous |poisonous )?snakes?",
        "snakes, vipers, cobras", "venomous snakes",
        "Quick to strike, and its venom burns (Constitution DC 11 for half).",
        toxin=("3d6", 11, True),
    ),
    "insect_swarm": Monster(
        "Swarm of Insects", 22, 12, 3, "4d4", (-4, 1, 0, -5, -2, -5), 2, "beast",
        r"(?:insect |bee |wasp |beetle |locust )swarms?"
        r"|swarms? of (?:insects|bees|wasps|beetles|locusts|flies|spiders|centipedes)",
        "swarms of insects, bees, wasps or beetles", "swarms of insects",
        "Weapons pass through it for half damage; it bites half as hard once half of it is gone.",
        fearless=True, swarm=True, resists=_WEAPONS,
    ),
    "flying_sword": Monster(
        "Flying Sword", 17, 17, 3, "1d8+1", (1, 4, 0, -5, -3, -5), 1, "construct",
        r"(?:flying|dancing|animated|floating) (?:swords?|blades?|weapons?)",
        "flying or animated weapons", "flying swords",
        "Hard to hit, easy to break. It feels no fear and no poison.",
        fearless=True, immune=("poison", "psychic"),
    ),
    "animated_armor": Monster(
        "Animated Armor", 33, 18, 4, "1d6+2", (2, 0, 1, -5, -4, -5), 2, "construct",
        r"(?:animated|living|haunted|empty) (?:suits? of )?armou?rs?|helmed horrors?",
        "animated armor, empty suits that walk", "suits of animated armor",
        "Two blows a turn from an empty suit. It feels no fear and no poison.",
        attacks=2, fearless=True, immune=("poison", "psychic"),
    ),
    "dretch": Monster(
        "Dretch", 18, 11, 2, "1d6", (0, 0, 1, -3, -1, -4), 1, "fiend",
        r"dretch(?:es)?|lesser demons?", "dretches, the least of demons", "dretches",
        "The least of demons: weak claws, but fire, cold and lightning do it half harm.",
        attacks=2, resists=("cold", "fire", "lightning"), immune=("poison",),
    ),
    "sahuagin": Monster(
        "Sahuagin", 22, 12, 3, "1d6+1", (1, 0, 1, 1, 1, -1), 2, "humanoid",
        r"sahuagins?|shark ?folk|fish ?(?:folk|m[ae]n)|deep ones?",
        "sahuagin, fish-folk raiders from the sea", "sahuagin",
        "Bites and stabs in the same turn. They take captives back to the sea.",
        attacks=2, fate="captured", loot=("2d6", "sp", 1), people=True,
    ),
    "crocodile": Monster(
        "Crocodile", 19, 12, 4, "1d10+2", (2, 0, 1, -4, 0, -3), 2, "beast",
        r"(?:giant )?(?:crocodiles?|alligators?)", "crocodiles, alligators", "crocodiles",
        "What its jaws close on, it holds (restrained).",
        grabs="is caught fast in the crocodile's jaws",
    ),
    "cockatrice": Monster(
        "Cockatrice", 27, 11, 3, "1d4+1", (-2, 1, 1, -4, 1, -3), 2, "monstrosity",
        r"cockatrices?", "cockatrices", "cockatrices",
        "A peck that can begin to turn you to stone (Constitution DC 11 or restrained).",
        gaze=(11, "feels the cockatrice's bite stiffen their flesh toward stone"),
    ),
    "rust_monster": Monster(
        "Rust Monster", 27, 14, 3, "1d8+1", (1, 1, 1, -4, 1, -2), 2, "monstrosity",
        r"rust monsters?", "rust monsters, metal-eaters", "rust monsters",
        "Its feelers rot metal armour: -1 AC for the rest of the fight. Leather is safe.",
        corrodes=True,
    ),
    "lion": Monster(
        "Lion", 26, 12, 5, "1d8+3", (3, 2, 1, -4, 1, -1), 2, "beast",
        r"(?:mountain )?lion(?:s|ess|esses)?|(?:sabre-toothed |saber-toothed )?tigers?"
        r"|panthers?|leopards?|great cats?|big cats?",
        "lions, tigers, panthers and other big cats", "big cats",
        "Pounces: a Strength save (DC 13) or you're knocked down. Better with a mate nearby.",
        trips=13, pack=True,
    ),
    "commoner": Monster(
        "Commoner", 4, 10, 2, "1d4", (0, 0, 0, 0, 0, 0), 1, "humanoid",
        r"(?:commoners?|villagers?|peasants?|farmers?|farmhands?|miners?|merchants?|shopkeepers?|"
        r"innkeepers?|bartenders?|barmaids?|fisher(?:man|men|folk)|sailors?|beggars?|servants?|"
        r"townsfolk|bakers?|cooks?|weavers?|clerks?|scribes?|old (?:man|woman|men|women))(?!['’])",
        "ordinary people with no training for a fight: farmers, miners, merchants, sailors, "
        "servants, the old", "commoners",
        "No fighter at all: one good hit ends it. What people say of you afterwards is another "
        "matter.",
        fate="captured", loot=("2d6", "sp", 1), people=True,
    ),
    "imp": Monster(
        "Imp", 10, 13, 5, "1d4+3", (-2, 3, 1, 0, 1, 2), 2, "fiend",
        r"imps?|quasits?", "imps, quasits, tiny tempters", "imps",
        "Its sting burns (Constitution DC 11 for half). Fire and poison do nothing to it.",
        lane="back", toxin=("3d6", 11, True), magic_resist=True,
        resists=("cold",), immune=("fire", "poison"),
    ),
    "spy": Monster(
        "Spy", 27, 12, 4, "1d6+2", (0, 2, 0, 1, 2, 3), 2, "humanoid",
        r"spy|the spies|spymasters?|secret agents?", "spies and secret agents", "spies",
        "Strikes from an unexpected angle: its first hit does 2d6 more.",
        attacks=2, fate="captured", loot=("2d6", "gp", 1), people=True,
        charge=("2d6", "strikes from an unexpected angle"),
    ),
    # --- Level 3 to 5: things with a trick ------------------------------------------------
    "ghast": Monster(
        "Ghast", 36, 13, 5, "2d6+3", (3, 3, 0, 0, 0, -1), 4, "undead",
        r"ghasts?", "ghasts, stinking lords of ghouls", "ghasts",
        "Its claws can paralyse even elves (Constitution DC 10).",
        fearless=True, paralyses=10, resists=("necrotic",), immune=("poison",),
    ),
    "giant_constrictor": Monster(
        "Giant Constrictor", 60, 12, 6, "2d8+4", (4, 2, 1, -5, 0, -4), 4, "beast",
        r"(?:giant )?constrictors?(?: snakes?)?|pythons?|anacondas?|giant (?:snakes?|serpents?)",
        "giant snakes, constrictors, great serpents", "giant snakes",
        "Coils around what it hits and squeezes (restrained).",
        grabs="is wrapped in crushing coils", 
    ),
    "ankheg": Monster(
        "Ankheg", 39, 14, 5, "3d6+3", (3, 0, 1, -5, 1, -2), 4, "monstrosity",
        r"ankhegs?|giant (?:insects?|beetles?|mantis(?:es)?)",
        "ankhegs, giant burrowing insects", "ankhegs",
        "Bursts from the ground, bites with acid, and sprays it once down your front rank.",
       blast=("3d6", 13, 6, "sprays a line of acid", "acid", "front"),
    ),
    "ochre_jelly": Monster(
        "Ochre Jelly", 45, 8, 4, "3d6+2", (2, -2, 2, -4, -2, -5), 4, "ooze",
        r"ochre jell(?:y|ies)|(?:gr[ae]y|green) oozes?|(?:living|green) slimes?",
        "ochre jellies, slimes and lesser oozes", "ochre jellies",
        "Blades and lightning do it no harm at all. Use clubs, arrows, fire or cold.",
        fearless=True, resists=("acid",), immune=("lightning", "slashing"),
    ),
    "berserker": Monster(
        "Berserker", 67, 13, 5, "1d12+3", (3, 1, 3, -1, 0, -1), 4, "humanoid",
        r"berserkers?|barbarian (?:warriors?|raiders?)|savage warriors?",
        "berserkers, barbarian warriors", "berserkers",
        "A great axe and no fear at all. It never breaks and never gives up.",
        fearless=True, people=True, loot=("2d6", "sp", 1),
    ),
    "will_o_wisp": Monster(
        "Will-o'-Wisp", 22, 19, 4, "2d8", (-5, 9, 0, 1, 2, 0), 4, "undead",
        r"will[- ]o['’]?[- ]?(?:the[- ])?wisps?|corpse lights?|ghost lights?",
        "will-o'-wisps, lights that lure travellers", "will-o'-wisps",
        "Almost impossible to hit, and lightning does nothing. Area magic finds it best.",
        lane="back", fearless=True,
        resists=("acid", "cold", "fire", "necrotic", "thunder"), immune=("lightning", "poison"),
    ),
    "griffon": Monster(
        "Griffon", 59, 12, 6, "1d10+4", (4, 2, 3, -4, 1, -1), 4, "monstrosity",
        r"griffons?|gryphons?|hippogriffs?|giant eagles?",
        "griffons, hippogriffs, giant eagles", "griffons",
        "Beak and claws, twice a turn, out of the sky.",
        attacks=2, 
    ),
    "ettercap": Monster(
        "Ettercap", 44, 13, 4, "1d8+2", (2, 2, 1, -2, 1, -1), 4, "monstrosity",
        r"ettercaps?|spider[- ]folk", "ettercaps, spider-herders", "ettercaps",
        "Two strikes a turn, and its bite poisons (Constitution DC 11). It keeps spiders.",
        attacks=2, poisons=11,
    ),
    "knight": Monster(
        "Knight", 52, 18, 5, "2d6+3", (3, 0, 4, 0, 2, 2), 5, "humanoid",
        r"(?:black |dark |robber )?knights?|cavaliers?|templars?", "knights, templars", "knights",
        "Plate armour and two greatsword blows a turn.",
        attacks=2, fate="captured", loot=("3d6", "gp", 1), people=True,
    ),
    "green_hag": Monster(
        "Green Hag", 82, 17, 6, "2d8+4", (4, 1, 3, 1, 2, 2), 5, "fey",
        r"(?:green |sea |night |swamp )?hags?|crones?", "hags, crones, evil fey witches", "hags",
        "Claws that tear like iron under a borrowed face. She would rather bargain than bleed.",
        fate="captured", loot=("3d6", "gp", 1),
    ),
    "mummy": Monster(
        "Mummy", 58, 11, 5, "5d6+3", (3, -1, 2, -2, 2, 1), 5, "undead",
        r"mumm(?:y|ies)", "mummies", "mummies",
        "Its glare freezes the heart (Wisdom DC 11) and its fist rots life away. Burn it.",
        fearless=True, dread=11, drains=True, loot=("2d6", "gp", 1),
        immune=("necrotic", "poison"), weak=("fire",),
    ),
    "winter_wolf": Monster(
        "Winter Wolf", 75, 13, 6, "2d6+4", (4, 1, 2, -2, 1, -1), 5, "monstrosity",
        r"(?:winter|frost|ice|snow) wol(?:f|ves)", "winter wolves, frost wolves", "winter wolves",
        "Breathes killing cold over the party and drags down what it bites (Strength DC 14).",
        pack=True, trips=14, immune=("cold",),
        blast=("4d8", 12, 5, "breathes a blast of freezing wind", "cold", None),
    ),
    "phase_spider": Monster(
        "Phase Spider", 32, 13, 4, "1d10+2", (2, 2, 1, -2, 0, -2), 5, "monstrosity",
        r"phase spiders?", "phase spiders, spiders that step between worlds", "phase spiders",
        "Steps out of nowhere to bite: 4d8 venom, half on a Constitution save (DC 11).",
        archer=True, toxin=("4d8", 11, True),
    ),
    "doppelganger": Monster(
        "Doppelganger", 52, 14, 6, "1d6+4", (0, 4, 2, 0, 1, 2), 5, "monstrosity",
        r"doppelgangers?|shape-?(?:shift|chang)ers?|changelings?",
        "doppelgangers, shapeshifting impostors", "doppelgangers",
        "Wears a friend's face until the first blow, which does 3d6 more.",
        attacks=2, fate="captured", loot=("3d6", "gp", 1),
        charge=("3d6", "strikes while still wearing a friendly face"),
    ),
    "bearded_devil": Monster(
        "Bearded Devil", 52, 13, 5, "1d10+3", (5, 2, 4, -1, 0, 2), 5, "fiend",
        r"(?:bearded )?devils?|fiends?", "devils, fiends", "devils",
        "Glaive and poison beard (Constitution DC 12). Fire does nothing; ordinary steel half.",
        attacks=2, fearless=True, magic_resist=True, poisons=12,
        resists=("cold",), immune=("fire", "poison"),
    ),
    "nightmare": Monster(
        "Nightmare Steed", 68, 13, 6, "4d6+6", (4, 2, 3, 0, 1, 2), 5, "fiend",
        r"nightmare (?:steeds?|horses?)|hell ?(?:horses?|steeds?)",
        "nightmares, burning horses from hell", "nightmare steeds",
        "Hooves of fire. Fire can't hurt it.",
       immune=("fire",),
    ),
    "black_pudding": Monster(
        "Black Pudding", 85, 7, 5, "4d8+6", (3, -3, 3, -5, -2, -5), 7, "ooze",
        r"black puddings?", "black puddings, great acid oozes", "black puddings",
        "Acid that eats armour. Blades, cold, acid and lightning do nothing to it: use fire.",
        fearless=True, corrodes=True, 
        immune=("acid", "cold", "lightning", "slashing"),
    ),
    "ghost": Monster(
        "Ghost", 45, 11, 5, "4d6+3", (-2, 1, 0, 0, 1, 3), 7, "undead",
        r"ghosts?(?! lights?)|poltergeists?", "ghosts of the restless dead", "ghosts",
        "A face that stops the heart (Wisdom DC 13 or frightened). Radiance and force reach it.",
        fearless=True, dread=13,
        resists=("acid", "cold", "fire", "lightning", "thunder"), immune=("necrotic", "poison"),
    ),
    "dragon_wyrmling": Monster(
        "Dragon Wyrmling", 75, 17, 6, "1d10+7", (4, 2, 5, 1, 2, 4), 7, "dragon",
        r"(?:dragon )?wyrmlings?|(?:baby|hatchling|infant|little|small) dragons?|dragon hatchlings?",
        "dragon wyrmlings and hatchlings", "dragon wyrmlings",
        "Small for a dragon, but it still breathes fire over the whole party (Dexterity DC 13).",
        loot=("4d6", "gp", 5), immune=("fire",),
        blast=("7d6", 13, 5, "breathes a gout of flame", "fire", None),
    ),
    # --- Level 5 to 10: elementals, golems and lords of the wild ---------------------------
    "wraith": Monster(
        "Wraith", 67, 13, 6, "4d8+3", (-2, 3, 3, 1, 2, 2), 9, "undead",
        r"wraiths?", "wraiths, life-stealing dead", "wraiths",
        "Drinks your life: maximum HP lost until a long rest. Radiance hurts it in full.",
        fearless=True, drains=True,
        resists=("acid", "cold", "fire", "lightning", "thunder"), immune=("necrotic", "poison"),
    ),
    "gladiator": Monster(
        "Gladiator", 112, 16, 7, "2d6+4", (7, 5, 6, 0, 4, 2), 9, "humanoid",
        r"(?<!folk )gladiators?|pit fighters?|arena champions?",
        "gladiators, arena champions", "gladiators",
        "Three blows a turn from someone who fights for a living.",
        attacks=3, fate="captured", loot=("4d6", "gp", 1), people=True,
    ),
    "bulette": Monster(
        "Bulette", 94, 17, 7, "4d12+4", (4, 0, 5, -4, 0, -3), 9, "monstrosity",
        r"bulettes?|land ?sharks?", "bulettes, land sharks", "bulettes",
        "Erupts from the ground with one terrible bite.",
    ),
    "shambling_mound": Monster(
        "Shambling Mound", 136, 15, 7, "2d8+4", (4, -1, 3, -3, 0, -3), 9, "plant",
        r"shambling mounds?|shamblers?|vine horrors?|living vines?",
        "shambling mounds, walking rot and vines", "shambling mounds",
        "Engulfs what it hits. Lightning only feeds it; fire and cold do half.",
        attacks=2, fearless=True, grabs="is dragged into the rotting vines",
        resists=("cold", "fire"), immune=("lightning",),
    ),
    "air_elemental": Monster(
        "Air Elemental", 90, 15, 8, "2d8+5", (2, 5, 2, -2, 0, -2), 9, "elemental",
        r"(?:air|wind|storm) elementals?|living whirlwinds?", "air elementals", "air elementals",
        "A living storm. Ordinary weapons, lightning and thunder do it half harm.",
        attacks=2, fearless=True,
        resists=("lightning", "thunder"), immune=("poison",),
    ),
    "earth_elemental": Monster(
        "Earth Elemental", 126, 17, 8, "2d8+5", (5, -1, 5, -3, 0, -3), 9, "elemental",
        r"(?:earth|stone|rock) elementals?", "earth elementals", "earth elementals",
        "Walking bedrock. Thunder shatters it; ordinary weapons do half.",
        attacks=2, fearless=True, immune=("poison",), weak=("thunder",),
    ),
    "fire_elemental": Monster(
        "Fire Elemental", 102, 13, 6, "3d6+3", (0, 3, 3, -2, 0, -2), 9, "elemental",
        r"(?:fire|flame|magma) elementals?|living flames?", "fire elementals", "fire elementals",
        "Living flame. Fire does nothing to it and ordinary weapons do half.",
        attacks=2, fearless=True, immune=("fire", "poison"),
    ),
    "water_elemental": Monster(
        "Water Elemental", 114, 14, 7, "2d8+4", (4, 2, 4, -3, 0, -1), 9, "elemental",
        r"(?:water|ice) elementals?|living waves?", "water elementals", "water elementals",
        "A wave that hits back, and pulls you under. Ordinary weapons do half.",
        attacks=2, fearless=True, grabs="is pulled under the churning water",
        resists=("acid",), immune=("poison",),
    ),
    "flesh_golem": Monster(
        "Flesh Golem", 93, 9, 7, "2d8+4", (4, -1, 4, -2, 0, -3), 9, "construct",
        r"flesh golems?|stitched (?:m[ae]n|horrors?)|patchwork (?:m[ae]n|monsters?)",
        "flesh golems, stitched monsters", "flesh golems",
        "Lightning only wakes it further. Spells slide off (advantage on its saves).",
        attacks=2, fearless=True, magic_resist=True, immune=("lightning", "poison"),
    ),
    "chimera": Monster(
        "Chimera", 114, 14, 7, "2d6+5", (4, 0, 4, -4, 2, 0), 10, "monstrosity",
        r"chim(?:era|aera)s?", "chimeras", "chimeras",
        "Three heads, three attacks, and the dragon one breathes fire (Dexterity DC 15).",
        attacks=3, great=True, blast=("7d8", 15, 5, "breathes fire from its dragon head", "fire", None),
    ),
    "medusa": Monster(
        "Medusa", 127, 15, 5, "2d6+3", (0, 2, 3, 1, 1, 2), 10, "monstrosity",
        r"medusas?|gorgons?", "medusas", "medusas",
        "Meet her eyes and turn to stone (Constitution DC 14 or restrained).",
        attacks=3, great=True, loot=("4d6", "gp", 1),
        gaze=(14, "meets the medusa's eyes and begins to turn to stone"),
    ),
    "vrock": Monster(
        "Vrock", 104, 15, 6, "2d8+3", (3, 5, 4, -1, 4, 2), 10, "fiend",
        r"vrocks?|(?<!lesser )demons?", "demons", "demons",
        "A vulture demon trailing poison spores. Spells slide off; most elements do half.",
        attacks=2, great=True, fearless=True, magic_resist=True, poisons=14,
        resists=("cold", "fire", "lightning"), immune=("poison",),
    ),
    "stone_giant": Monster(
        "Stone Giant", 126, 17, 9, "3d8+6", (6, 5, 8, 0, 4, -1), 11, "giant",
        r"stone giants?", "stone giants", "stone giants",
        "Hurls boulders past your front line, two a turn.",
        attacks=2, great=True, archer=True, fate="robbed", loot=("5d6", "gp", 1),
    ),
    "giant_ape": Monster(
        "Giant Ape", 157, 12, 9, "3d10+6", (6, 2, 4, -2, 1, -2), 11, "beast",
        r"giant apes?|giant gorillas?", "giant apes", "giant apes",
        "Two crushing fists a turn, or a boulder.",
        attacks=2, great=True,
    ),
    "oni": Monster(
        "Oni", 110, 16, 7, "2d10+4", (4, 3, 6, 2, 4, 5), 11, "giant",
        r"onis?|ogre mag(?:e|es|i)", "oni, ogre mages", "oni",
        "Heals 10 a turn and opens with a blast of cold (Dexterity DC 13).",
        attacks=2, great=True, magic_resist=True, loot=("4d6", "gp", 1), regenerates=(10, ""),
        blast=("8d8", 13, None, "looses a cone of cold", "cold", None),
    ),
    "assassin": Monster(
        "Assassin", 78, 15, 6, "1d6+3", (0, 6, 2, 4, 0, 0), 12, "humanoid",
        r"assassins?|hired killers?", "assassins, hired killers", "assassins",
        "Poisoned blades: 7d6 with every hit, half on a Constitution save (DC 15).",
        attacks=2, archer=True, loot=("4d6", "gp", 1), people=True, toxin=("7d6", 15, True),
        charge=("4d6", "strikes from the dark"),
    ),
    "frost_giant": Monster(
        "Frost Giant", 138, 15, 9, "3d12+6", (6, -1, 8, -1, 3, 4), 12, "giant",
        r"(?:frost|ice) giants?", "frost giants", "frost giants",
        "Two greataxe blows a turn. Cold is nothing to it.",
        attacks=2, great=True, loot=("4d6", "gp", 5), immune=("cold",),
    ),
    "hydra": Monster(
        "Hydra", 172, 15, 8, "1d10+5", (5, 1, 5, -4, 0, -2), 12, "monstrosity",
        r"hydras?", "hydras", "hydras",
        "Five heads, five bites, and it heals 10 a turn as they regrow. Fire stops that.",
        attacks=5, great=True, regenerates=(10, "burned"),
    ),
    "cloud_giant": Monster(
        "Cloud Giant", 200, 14, 12, "3d8+8", (8, 0, 10, 1, 7, 7), 14, "giant",
        r"cloud giants?", "cloud giants", "cloud giants",
        "Two morningstar blows a turn from a proud lord of the sky.",
        attacks=2, great=True, archer=True, fate="captured", loot=("6d6", "gp", 5),
    ),
    "treant": Monster(
        "Treant", 138, 16, 10, "3d6+6", (6, -1, 5, 1, 3, 1), 14, "plant",
        r"treants?|tree ?folk|walking trees?|living trees?", "treants, walking trees", "treants",
        "Ancient and slow to anger. Fire hurts it twice over; clubs and arrows do half.",
        attacks=2, great=True, resists=("bludgeoning", "piercing"), weak=("fire",),
    ),
    # --- Level 11 and up ----------------------------------------------------------------
    "stone_golem": Monster(
        "Stone Golem", 178, 17, 10, "3d8+6", (6, -1, 5, -4, 0, -5), 15, "construct",
        r"(?:stone |clay |marble )golems?|(?<!flesh )(?<!iron )golems?|(?:living|animated|walking) statues?|coloss(?:us|i)",
        "stone golems, living statues", "stone golems",
        "Two hammering fists. Spells slide off it, and ordinary weapons do half.",
        attacks=2, great=True, fearless=True, magic_resist=True,
        immune=("poison", "psychic"),
    ),
    "remorhaz": Monster(
        "Remorhaz", 195, 17, 11, "8d10+7", (7, 1, 5, -3, 0, -3), 16, "monstrosity",
        r"remorhaz(?:es)?|polar worms?|ice worms?", "remorhazes, burning ice worms", "remorhazes",
        "One bite of teeth and furnace heat, and it doesn't let go. Fire and cold do nothing.",
        great=True, grabs="is clamped in its burning jaws", immune=("cold", "fire"),
    ),
    "roc": Monster(
        "Roc", 248, 15, 13, "4d8+9", (9, 4, 9, -4, 4, 3), 16, "monstrosity",
        r"rocs?|thunderbirds?", "rocs, birds the size of ships", "rocs",
        "A bird big enough to carry off elephants. What it grips, it keeps.",
        attacks=2, great=True, grabs="is gripped in its talons",
    ),
    "archmage": Monster(
        "Archmage", 99, 15, 9, "4d10", (0, 2, 1, 9, 6, 3), 17, "humanoid",
        r"arch-?mag(?:e|es|i)|arch-?wizards?|master wizards?|high (?:mages?|wizards?)",
        "archmages, master wizards", "archmages",
        "Opens with a cone of cold (Dexterity DC 17), then hurls fire. Spells slide off.",
        lane="back", archer=True, great=True, magic_resist=True, fate="captured",
        loot=("6d6", "gp", 5), people=True,
        blast=("8d8", 17, None, "looses a cone of cold", "cold", None),
    ),
    "vampire": Monster(
        "Vampire Lord", 144, 16, 9, "3d6+4", (4, 9, 4, 3, 7, 9), 17, "undead",
        r"(?:vampire|vampiric) (?:lords?|lad(?:y|ies)|counts?|countess(?:es)?|kings?|queens?|masters?)"
        r"|(?:true|master|elder|ancient) vampires?|dracula",
        "vampire lords (use vampire_spawn for lesser ones)", "vampire lords",
        "Heals 20 a turn unless radiance sears it, drains life, and shrugs off three spells.",
        attacks=2, great=True, fearless=True, legendary=3, drains=True,
        regenerates=(20, "seared"), loot=("6d6", "gp", 5), resists=("necrotic",),
    ),
    "storm_giant": Monster(
        "Storm Giant", 230, 16, 14, "6d6+9", (14, 2, 10, 3, 9, 9), 17, "giant",
        r"storm giants?", "storm giants", "storm giants",
        "Hurls lightning at the party (Dexterity DC 17). Lightning and thunder do nothing to it.",
        attacks=2, great=True, fate="captured", loot=("6d6", "gp", 10),
        resists=("cold",), immune=("lightning", "thunder"),
        blast=("12d8", 17, 5, "hurls a bolt of lightning", "lightning", None),
    ),
    "mummy_lord": Monster(
        "Mummy Lord", 97, 17, 9, "9d6+4", (4, 0, 8, 0, 9, 8), 19, "undead",
        r"mumm(?:y|ified) (?:lords?|kings?|queens?|pharaohs?|priests?)|pharaohs?|tomb (?:kings?|lords?)",
        "mummy lords, undead pharaohs", "mummy lords",
        "Dread, rot and a curse older than the kingdom. Fire is its one weakness.",
        great=True, fearless=True, magic_resist=True, legendary=3, dread=16,
        drains=True, loot=("8d6", "gp", 10), immune=("necrotic", "poison"), weak=("fire",),
    ),
    "purple_worm": Monster(
        "Purple Worm", 247, 18, 14, "3d8+9", (9, -2, 11, -5, 4, -3), 19, "monstrosity",
        r"(?:purple |giant |great |sand )worms?", "purple worms, giant worms", "purple worms",
        "Swallows heroes whole; its stinger carries 6d6 venom (Constitution DC 19 for half).",
        attacks=2, great=True, grabs="is swallowed to the waist", toxin=("6d6", 19, True),
    ),
    "iron_golem": Monster(
        "Iron Golem", 210, 20, 13, "3d8+7", (7, -1, 5, -4, 0, -5), 19, "construct",
        r"(?:iron|steel|metal|bronze) golems?", "iron golems", "iron golems",
        "Breathes poison (Dexterity DC 19). Fire mends it, spells slide off, plain steel does half.",
        attacks=2, great=True, fearless=True, magic_resist=True,
        immune=("fire", "poison", "psychic"),
        blast=("10d8", 19, 6, "breathes a cloud of poison gas", "poison", None),
    ),
    "balor": Monster(
        "Balor", 262, 19, 14, "5d8+8", (14, 2, 12, 5, 9, 12), 22, "fiend",
        r"balors?|balrogs?|demon (?:lords?|princes?|kings?)|greater demons?",
        "balors, demon lords", "balors",
        "A burning giant with a sword of lightning. Fire does nothing; most elements do half.",
        attacks=2, great=True, fearless=True, magic_resist=True, legendary=3,
        loot=("8d6", "gp", 10), resists=("cold", "lightning"), immune=("fire", "poison"),
    ),
    "pit_fiend": Monster(
        "Pit Fiend", 300, 19, 14, "4d8+7", (8, 8, 13, 6, 10, 7), 23, "fiend",
        r"pit fiends?|arch-?devils?|devil (?:lords?|princes?|kings?)|greater devils?",
        "pit fiends, lords of hell", "pit fiends",
        "Four attacks a turn, poisoned fangs and an aura of dread (Wisdom DC 21).",
        attacks=4, great=True, fearless=True, magic_resist=True, legendary=3,
        dread=21, poisons=21, loot=("8d6", "gp", 10), resists=("cold",), immune=("fire", "poison"),
    ),
    "lich": Monster(
        "Lich", 135, 17, 12, "4d10", (0, 10, 10, 12, 9, 3), 24, "undead",
        r"lich(?:es)?|undead (?:wizards?|sorcerers?|kings?)", "liches", "liches",
        "Spells that kill, a touch that paralyses (Constitution DC 18), and three refusals to die.",
        lane="back", archer=True, great=True, fearless=True, magic_resist=True,
        legendary=3, paralyses=18, loot=("10d6", "gp", 10),
        resists=("cold", "lightning", "necrotic"), immune=("poison",),
        blast=("8d8", 20, 5, "speaks a word of freezing death", "cold", None),
    ),
}  # fmt: skip

for _key, _changes in PACK.items():
    MONSTERS[_key] = replace(MONSTERS[_key], **_changes)

# What the older monsters are, and what hurts them (SRD 5.1 and 5.2.1).
OLD_KINDS: dict[str, Kind] = {
    **dict.fromkeys(
        ("bandit", "cultist", "guard", "orc", "bugbear", "hobgoblin", "goblin", "kobold", "thug",
         "gnoll", "veteran", "mage", "priest", "bandit_captain", "lizardfolk", "werewolf"),
        "humanoid",
    ),
    **dict.fromkeys(
        ("wolf", "dire_wolf", "giant_rat", "giant_spider", "giant_scorpion", "brown_bear", "boar"),
        "beast",
    ),
    **dict.fromkeys(
        ("skeleton", "zombie", "wight", "ghoul", "vampire_spawn", "specter", "shadow"), "undead"
    ),
    **dict.fromkeys(("ogre", "troll", "hill_giant", "ettin", "fire_giant"), "giant"),
    **dict.fromkeys(
        ("young_dragon", "adult_dragon", "young_white_dragon", "young_blue_dragon",
         "young_green_dragon", "young_black_dragon", "wyvern"),
        "dragon",
    ),
    **dict.fromkeys(
        ("owlbear", "harpy", "mimic", "minotaur", "manticore", "basilisk"), "monstrosity"
    ),
    "hell_hound": "fiend",
    "gelatinous_cube": "ooze",
    "gargoyle": "elemental",
}  # fmt: skip
_ELEMENTS = ("acid", "cold", "fire", "lightning", "thunder")
OLD_RESISTS: dict[str, tuple[str, ...]] = {
    "wight": ("necrotic",), "vampire_spawn": ("necrotic",), "specter": (*_ELEMENTS, *_WEAPONS),
    "shadow": _ELEMENTS,
}  # fmt: skip
OLD_IMMUNE: dict[str, tuple[str, ...]] = {
    "skeleton": ("poison",), "zombie": ("poison",), "ghoul": ("poison",), "wight": ("poison",),
    "specter": ("necrotic", "poison"), "shadow": ("necrotic", "poison"),
    "hell_hound": ("fire",), "young_dragon": ("fire",), "adult_dragon": ("fire",),
    "fire_giant": ("fire",), "young_white_dragon": ("cold",), "young_blue_dragon": ("lightning",),
    "young_green_dragon": ("poison",), "young_black_dragon": ("acid",), "gargoyle": ("poison",),
    "mimic": ("acid",), "gelatinous_cube": ("acid",),
}  # fmt: skip
OLD_WEAK: dict[str, tuple[str, ...]] = {"skeleton": ("bludgeoning",), "shadow": ("radiant",)}


def kind_of(key: str) -> Kind:
    if key in MONSTERS:
        return MONSTERS[key].kind
    return OLD_KINDS.get(key, "humanoid")


def resists(key: str) -> tuple[str, ...]:
    return MONSTERS[key].resists if key in MONSTERS else OLD_RESISTS.get(key, ())


def immune_to(key: str) -> tuple[str, ...]:
    return MONSTERS[key].immune if key in MONSTERS else OLD_IMMUNE.get(key, ())


def weak_to(key: str) -> tuple[str, ...]:
    return MONSTERS[key].weak if key in MONSTERS else OLD_WEAK.get(key, ())


# More than one size larger than a hero: too big to shove, grab, trip or throw (2024 rules).
HUGE = frozenset(
    """adult_dragon balor cloud_giant fire_giant frost_giant giant_ape giant_constrictor hill_giant
    hydra purple_worm remorhaz roc stone_giant storm_giant treant""".split()
)


def keys_where(flag: str) -> frozenset[str]:
    """The pack's monsters with a feature set: keys_where('archer')."""
    return frozenset(key for key, monster in MONSTERS.items() if getattr(monster, flag))


def defence_line(key: str) -> str:
    """'Immune to fire and poison. Resists cold. Weak to thunder.' or ''."""
    parts = []
    for word, types in (
        ("Immune to", immune_to(key)),
        ("Resists", resists(key)),
        ("Weak to", weak_to(key)),
    ):
        if types:
            listed = types[0] if len(types) == 1 else f"{', '.join(types[:-1])} and {types[-1]}"
            parts.append(f"{word} {listed}.")
    return " ".join(parts)
