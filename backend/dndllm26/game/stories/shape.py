"""What a ready-made adventure is made of. The stories themselves are in the files beside this one,
one to a file, and all of them are our own.

A story never names a monster for its strength, only what kind of trouble waits (a Foe on one of
the LADDERS). The game picks the monster and the number that make a fair fight for this party, so
every story can be played at any level from its own up.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Foe:
    ladder: str  # what kind of trouble, a key of LADDERS
    note: str  # who they are in this story and where
    name: str = ""  # for somebody with a name of their own
    boss: bool = False  # alone, and as strong as the party can take


@dataclass(frozen=True)
class Part:
    title: str
    goal: str  # what the hero is after, in the player's quest log: no secrets
    summary: str
    read: str = ""  # what the hero sees on arriving
    people: tuple[str, ...] = ()
    places: tuple[str, ...] = ()
    checks: tuple[str, ...] = ()
    foes: tuple[Foe, ...] = ()
    treasure: tuple[str, ...] = ()
    secrets: tuple[str, ...] = ()
    leads: tuple[str, ...] = ()
    ends: str = ""  # when this part is over


@dataclass(frozen=True)
class Story:
    number: int  # campaigns remember a story by its number, so it never changes
    title: str
    tone: str
    setting: str
    kind: str  # a few words for the shelf: "mystery in a harbour town"
    level: int  # made for heroes from this level
    blurb: str  # for the player: what it's about, nothing it hides
    parts: tuple[Part, ...]


# Weakest first. Each is one sort of trouble, so a story keeps its sense at every level.
LADDERS: dict[str, tuple[str, ...]] = {
    "raiders": ("bandit", "thug", "bandit_captain", "veteran", "gladiator", "assassin"),
    "soldiers": ("guard", "spy", "knight", "gladiator", "assassin"),
    "watch": ("guard", "knight", "guard_captain", "gladiator"),
    "cult": ("cultist", "spy", "priest", "knight", "mage", "archmage"),
    "bones": ("skeleton", "ghoul", "ghast", "wight", "wraith", "mummy_lord"),
    "drowned": ("zombie", "ghoul", "ghast", "wight", "wraith", "mummy_lord"),
    "haunted": ("flying_sword", "animated_armor", "will_o_wisp", "ghost", "wraith"),
    "wolves": ("wolf", "dire_wolf", "winter_wolf", "chimera"),
    "vermin": ("giant_rat", "giant_spider", "ettercap", "phase_spider", "bulette"),
    "swamp": ("giant_centipede", "crocodile", "giant_constrictor", "shambling_mound", "hydra"),
    "goblins": ("goblin", "hobgoblin", "ogre", "ettin", "troll", "oni"),
    "clockwork": ("flying_sword", "animated_armor", "gargoyle", "flesh_golem", "stone_golem",
                  "iron_golem"),
    "deep": ("venomous_snake", "sahuagin", "giant_constrictor", "water_elemental", "hydra"),
    "fire": ("dretch", "imp", "hell_hound", "fire_elemental", "fire_giant", "balor"),
    "giants": ("goblin", "orc", "ogre", "ettin", "hill_giant", "stone_giant", "frost_giant",
               "cloud_giant", "storm_giant"),
    "fey": ("stirge", "harpy", "ettercap", "green_hag", "shambling_mound", "treant"),
    "wyrms": ("kobold", "lizardfolk", "basilisk", "dragon_wyrmling", "young_white_dragon",
              "young_blue_dragon", "young_dragon", "adult_dragon"),
    "desert": ("venomous_snake", "insect_swarm", "giant_scorpion", "manticore", "medusa",
               "purple_worm"),
    "fiends": ("dretch", "imp", "bearded_devil", "nightmare", "vrock", "pit_fiend"),
    "beasts": ("boar", "brown_bear", "griffon", "owlbear", "giant_ape", "roc"),
    # What lays an egg on a ledge. An ape doesn't.
    "nests": ("venomous_snake", "cockatrice", "griffon", "wyvern", "roc"),
}  # fmt: skip


def _cost(key: str) -> int:
    from dndllm26.game.combat import ENEMY_COSTS

    return ENEMY_COSTS.get(key, 1)


def muster(foe: Foe, levels: int, heads: int) -> tuple[str, int]:
    """The monster and how many of it, for a party with this many levels between them. A boss takes
    the whole of what the party can face, anybody else about three quarters of it."""
    ladder = LADDERS[foe.ladder]
    most = max(1, levels if foe.boss else levels * 3 // 4)
    if foe.boss:
        return max((key for key in ladder if _cost(key) <= most), key=_cost, default=ladder[0]), 1
    limit = 2 if heads <= 1 else 4
    best = (ladder[0], 1)
    for key in ladder:
        count = min(limit, most // _cost(key))
        if count and _cost(key) * count > _cost(best[0]) * best[1]:
            best = (key, count)
    return best
