"""What the game knows about a monster: the one shape that every row has."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from dndllm26.game.book_2024 import Sting

Kind = Literal[
    "beast", "construct", "dragon", "elemental", "fiend", "giant", "humanoid", "fey",
    "monstrosity", "ooze", "plant", "undead", "aberration", "celestial",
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
    blast_save: str = "dexterity"  # what its breath is held off with
    huge: bool = False  # more than one size larger than a hero
    shy: bool = False  # an everyday word: a cat in the story isn't a foe
    lands: tuple[str, ...] = ()  # where it's met
