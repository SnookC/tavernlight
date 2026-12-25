"""The 2024 stat blocks (System Reference Document 5.2.1, CC-BY-4.0), for the monsters that Tavernlight
had from the older book: what changed, monster by monster.

`OLDER` holds the ones with rows of their own in catalog.py, `PACK` those in monsters.py. A blow is
simplified to one kind made `attacks` times, with dice chosen so that a turn deals what the book's does.
`rider` is what comes with every hit ("plus 5 (1d10) Lightning damage"), `sting` what comes with one hit
a turn, both without a save. `sick`: whoever is hit is poisoned until its next turn. `drops`: whoever is
hit falls prone.
"""

from __future__ import annotations

from typing import Any, NamedTuple

Saves = tuple[int, int, int, int, int, int]


class Sting(NamedTuple):
    """The worst thing in a foe's turn: dice of an element with one hit, all or nothing if it can be
    saved against."""

    dice: str
    element: str
    dc: int = 0
    save: str = "constitution"


def _page(
    hp: int, ac: int, attack: int, damage: str, attacks: int, saves: Saves, **more: Any
) -> dict[str, Any]:
    return {"hp": hp, "ac": ac, "attack": attack, "damage": damage, "attacks": attacks,
            "saves": saves, **more}  # fmt: skip


OLDER: dict[str, dict[str, Any]] = {
    "bandit": _page(11, 12, 3, "1d6+1", 1, (0, 1, 1, 0, 0, 0)),
    "goblin": _page(10, 15, 4, "1d6+2", 1, (-1, 2, 0, 0, -1, -1)),
    "wolf": _page(11, 12, 4, "1d6+2", 1, (2, 2, 1, -4, 1, -2), drops=True),
    "skeleton": _page(13, 14, 5, "1d6+3", 1, (0, 3, 2, -2, -1, -3)),
    "cultist": _page(9, 12, 3, "1d4+2", 1, (0, 1, 0, 0, 2, 0)),
    "ogre": _page(68, 11, 6, "2d8+4", 1, (4, -1, 3, -3, -2, -2)),
    "guard": _page(11, 16, 3, "1d6+1", 1, (1, 1, 1, 0, 0, 0)),
    "kobold": _page(7, 14, 4, "1d4+2", 1, (-2, 2, -1, -1, -2, -1)),
    "zombie": _page(15, 8, 3, "1d8+1", 1, (1, -2, 3, -4, 0, -3)),
    "specter": _page(22, 12, 4, "2d6", 1, (-5, 2, 0, 0, 0, 0)),
    "shadow": _page(27, 12, 4, "1d6+2", 1, (-2, 2, 1, -2, 0, -1)),
    "brown_bear": _page(22, 11, 5, "1d6+3", 2, (3, 1, 2, -4, 1, -2), drops=True),
    "boar": _page(13, 11, 3, "1d6+1", 1, (1, 0, 2, -4, -1, -3)),
    "hell_hound": _page(58, 15, 5, "1d8+3", 2, (3, 1, 2, -2, 1, -2), rider=("1d6", "fire")),
    "manticore": _page(68, 14, 5, "1d8+3", 3, (3, 3, 3, -2, 1, -1)),
    "wyvern": _page(127, 14, 7, "2d8+3", 2, (4, 0, 3, -3, 1, -2), sting=Sting("7d6", "poison"), sick=True),
    "gelatinous_cube": _page(63, 6, 4, "3d6+2", 1, (2, -4, 5, -5, -2, -5)),
    "basilisk": _page(52, 15, 5, "2d6+3", 1, (3, -1, 2, -4, -1, -2), rider=("2d6", "poison")),
    "giant_scorpion": _page(52, 15, 5, "1d6+3", 3, (3, 1, 2, -5, -1, -4), sting=Sting("2d10", "poison")),
    "giant_spider": _page(26, 14, 5, "1d8+3", 1, (2, 3, 1, -4, 0, -3), rider=("2d6", "poison")),
    "bugbear": _page(33, 14, 4, "2d6+2", 1, (2, 2, 1, -1, 0, -1)),
    "giant_rat": _page(7, 13, 5, "1d4+3", 1, (-2, 5, 0, -4, 0, -3)),
    "hobgoblin": _page(11, 18, 3, "2d10+1", 1, (1, 1, 1, 0, 0, -1)),
    "dire_wolf": _page(22, 14, 5, "1d10+3", 1, (3, 2, 2, -4, 1, -2), drops=True),
    "thug": _page(32, 12, 4, "1d6+2", 1, (2, 1, 2, 0, 0, 0)),
    "owlbear": _page(59, 13, 7, "2d8+5", 2, (5, 1, 3, -4, 1, -2)),
    "young_white_dragon": _page(123, 17, 7, "2d4+4", 3, (4, 3, 4, -2, 3, 1), rider=("1d4", "cold")),
    "young_blue_dragon": _page(152, 18, 9, "2d6+5", 3, (5, 4, 4, 2, 5, 3), rider=("1d10", "lightning")),
    "young_green_dragon": _page(136, 18, 7, "2d6+4", 3, (4, 4, 3, 3, 4, 2), rider=("2d6", "poison")),
    "young_black_dragon": _page(127, 18, 7, "2d4+4", 3, (4, 5, 3, 1, 3, 2), rider=("1d6", "acid")),
    "werewolf": _page(71, 15, 5, "2d6+4", 2, (3, 2, 2, 0, 0, 0)),
    "vampire_spawn": _page(90, 16, 6, "2d4+3", 2, (3, 6, 3, 0, 3, 1), sting=Sting("3d6", "necrotic", 14)),
    "bandit_captain": _page(52, 15, 5, "1d6+3", 2, (4, 5, 2, 2, 2, 2)),
    "ettin": _page(85, 12, 7, "2d8+5", 2, (5, -1, 3, -2, 0, -1), drops=True),
    "mage": _page(81, 15, 6, "3d8+3", 3, (-1, 2, 0, 6, 4, 0)),
    "priest": _page(38, 13, 5, "2d10", 2, (3, 0, 1, 1, 3, 1)),
    "gnoll": _page(27, 15, 4, "1d6+2", 1, (2, 1, 0, -2, 0, -2)),
    "ghoul": _page(22, 12, 4, "1d6+2", 2, (1, 2, 0, -2, 0, -2)),
    "harpy": _page(38, 11, 3, "2d4+1", 1, (1, 1, 1, -2, 0, 1)),
    "veteran": _page(65, 17, 5, "2d6+3", 2, (3, 1, 2, 0, 0, 0)),
    "gargoyle": _page(67, 15, 4, "2d4+2", 2, (2, 0, 3, -2, 0, -2)),
    "mimic": _page(58, 12, 5, "1d8+3", 1, (3, 1, 2, -3, 1, -1), rider=("1d8", "acid")),
    "minotaur": _page(85, 14, 6, "1d12+4", 1, (4, 0, 3, -2, 3, -1), rider=("3d6", "necrotic")),
    "wight": _page(82, 14, 4, "1d8+2", 2, (2, 2, 3, 0, 1, 2), rider=("1d8", "necrotic")),
    "troll": _page(94, 15, 7, "2d6+4", 3, (4, 1, 5, -2, -1, -2)),
    "hill_giant": _page(105, 13, 8, "3d8+5", 2, (5, -1, 4, -3, -1, -2), drops=True),
    "young_dragon": _page(178, 18, 10, "2d6+6", 3, (6, 4, 5, 2, 4, 4), rider=("1d6", "fire")),
    "fire_giant": _page(162, 18, 11, "4d6+7", 2, (7, 3, 10, 0, 2, 5), rider=("3d6", "fire")),
    "adult_dragon": _page(256, 19, 14, "1d10+8", 3, (8, 6, 7, 3, 7, 6), rider=("2d4", "fire")),
}  # fmt: skip

_WEAPONS = ("bludgeoning", "piercing", "slashing")
_NO_TOXIN: dict[str, Any] = {"toxin": None, "poisons": 0}
PACK: dict[str, dict[str, Any]] = {
    "stirge": _page(5, 13, 5, "1d6+3", 1, (-3, 3, 0, -4, -1, -2)),
    "giant_centipede": _page(9, 14, 4, "1d4+2", 1, (-3, 2, 1, -5, -2, -4), sick=True, **_NO_TOXIN),
    "venomous_snake": _page(5, 12, 4, "1d4+2", 1, (-4, 2, 0, -5, 0, -4), rider=("1d6", "poison"), **_NO_TOXIN),
    "insect_swarm": _page(19, 11, 3, "2d4+1", 1, (-4, 1, 2, -5, -2, -5)),
    "flying_sword": _page(14, 17, 4, "1d8+2", 1, (1, 4, 0, -5, -3, -5)),
    "dretch": _page(18, 11, 3, "1d6+1", 1, (1, 0, 1, -3, -1, -4)),
    "sahuagin": _page(22, 12, 3, "1d6+1", 2, (1, 0, 1, 1, 1, -1), kind="fiend", resists=("acid", "cold")),
    "crocodile": _page(13, 12, 4, "1d8+2", 1, (2, 0, 3, -4, 0, -3)),
    "cockatrice": _page(22, 11, 3, "1d4+1", 1, (-2, 1, 1, -4, 1, -3)),
    "rust_monster": _page(33, 14, 3, "1d8+1", 1, (1, 1, 1, -4, 1, -2)),
    "lion": _page(22, 12, 5, "1d8+3", 2, (3, 2, 0, -4, 1, -1), dread=11),
    "imp": _page(21, 13, 5, "1d6+3", 1, (-2, 3, 1, 0, 1, 2), rider=("2d6", "poison"), **_NO_TOXIN),
    "spy": _page(27, 12, 4, "1d6+2", 1, (0, 2, 0, 1, 2, 3), rider=("2d6", "poison"), charge=None),
    "ghast": _page(36, 13, 5, "2d6+3", 1, (3, 3, 0, 0, 2, -1)),
    "giant_constrictor": _page(60, 12, 6, "2d6+5", 2, (4, 2, 1, -5, 0, -4)),
    "ankheg": _page(45, 14, 5, "2d6+3", 1, (3, 0, 2, -5, 1, -2), rider=("1d6", "acid")),
    "ochre_jelly": _page(52, 8, 4, "3d6+2", 1, (2, -2, 2, -4, -2, -5)),
    "will_o_wisp": _page(27, 19, 4, "2d8+2", 1, (-5, 9, 0, 1, 2, 0)),
    "griffon": _page(59, 12, 6, "1d8+4", 2, (4, 2, 3, -4, 1, -1)),
    "ettercap": _page(44, 13, 4, "1d8+2", 2, (2, 2, 1, -2, 1, -1), sting=Sting("1d4", "poison"), sick=True),
    "knight": _page(52, 18, 5, "2d6+3", 2, (3, 0, 4, 0, 2, 2), rider=("1d8", "radiant"), fearless=True),
    "green_hag": _page(82, 17, 6, "1d8+4", 2, (4, 1, 3, 1, 2, 2), rider=("1d6", "poison")),
    "mummy": _page(58, 11, 5, "1d10+3", 2, (3, -1, 2, -2, 3, 1), rider=("3d6", "necrotic")),
    "winter_wolf": _page(75, 13, 6, "2d6+4", 1, (4, 1, 2, -2, 1, -1), drops=True, trips=0),
    "phase_spider": _page(45, 14, 5, "1d10+3", 2, (2, 3, 1, -2, 0, -2), rider=("2d8", "poison"), **_NO_TOXIN),
    "doppelganger": _page(52, 14, 6, "2d6+4", 2, (0, 4, 2, 0, 1, 2), charge=None, dread=12),
    "bearded_devil": _page(58, 13, 5, "1d10+3", 2, (5, 2, 4, -1, 0, 4), sick=True, poisons=0),
    "nightmare": _page(68, 13, 6, "2d8+4", 1, (4, 2, 3, 0, 1, 2), rider=("3d6", "fire")),
    "black_pudding": _page(68, 7, 5, "4d6+3", 1, (3, -3, 3, -5, -2, -5)),
    "ghost": _page(45, 11, 5, "3d10+3", 2, (-2, 1, 0, 0, 1, 3)),
    "dragon_wyrmling": _page(75, 17, 6, "1d10+4", 2, (4, 2, 3, 1, 2, 2), rider=("1d6", "fire")),
    "bulette": _page(94, 17, 7, "2d12+4", 2, (4, 0, 5, -4, 0, -3)),
    "shambling_mound": _page(110, 15, 7, "1d6+4", 3, (4, -1, 3, -3, 0, -3), rider=("2d4", "lightning")),
    "earth_elemental": _page(147, 17, 8, "2d8+5", 2, (5, -1, 5, -3, 0, -3)),
    "fire_elemental": _page(93, 13, 6, "2d6+3", 2, (0, 3, 3, -2, 0, -2), sting=Sting("1d10", "fire")),
    "water_elemental": _page(114, 14, 7, "2d8+4", 2, (4, 2, 4, -3, 0, -1), drops=True, trips=0),
    "flesh_golem": _page(127, 9, 7, "2d8+4", 2, (4, -1, 4, -2, 0, -3), rider=("1d8", "lightning")),
    "chimera": _page(114, 14, 7, "1d10+4", 3, (4, 0, 4, -4, 2, 0)),
    "medusa": _page(127, 15, 6, "1d10+3", 3, (0, 3, 3, 1, 4, 2), sting=Sting("4d6", "poison"), **_NO_TOXIN),
    "vrock": _page(152, 15, 6, "2d6+3", 2, (3, 5, 4, -1, 4, 2), rider=("3d6", "poison")),
    "stone_giant": _page(126, 17, 9, "3d10+6", 2, (6, 5, 8, 0, 4, -1)),
    "giant_ape": _page(168, 12, 9, "3d10+6", 2, (6, 2, 4, -3, 1, -2)),
    "oni": _page(119, 17, 7, "1d12+4", 2, (4, 3, 6, 2, 4, 5), rider=("2d8", "necrotic")),
    "assassin": _page(97, 16, 7, "1d6+4", 3, (0, 7, 2, 6, 0, 0), rider=("5d6", "poison"), sick=True,
                      charge=None, resists=("poison",), **_NO_TOXIN),
    "frost_giant": _page(149, 15, 9, "2d12+6", 2, (6, -1, 8, -1, 3, 4), rider=("2d8", "cold")),
    "hydra": _page(184, 15, 8, "1d10+5", 5, (5, 1, 5, -4, 0, -2)),
    "cloud_giant": _page(200, 14, 12, "3d8+8", 2, (8, 0, 10, 1, 7, 3), rider=("2d6", "thunder")),
    "stone_golem": _page(220, 18, 10, "2d8+6", 2, (6, -1, 5, -4, 0, -5), rider=("2d8", "force")),
    "remorhaz": _page(195, 17, 11, "2d10+7", 1, (7, 1, 5, -3, 0, -3), rider=("4d6", "fire"),
                      sting=Sting("3d10", "fire")),
    "roc": _page(248, 15, 13, "3d12+9", 2, (9, 4, 5, -4, 4, -1)),
    "archmage": _page(170, 17, 9, "4d10+5", 4, (0, 2, 1, 9, 6, 3)),
    "vampire": _page(195, 16, 9, "1d8+4", 2, (4, 9, 9, 3, 7, 9), rider=("2d6", "necrotic"),
                     sting=Sting("3d8", "necrotic", 17), regenerates=None, drains=True),
    "storm_giant": _page(230, 16, 14, "4d6+9", 2, (14, 2, 10, 3, 10, 9), rider=("3d8", "lightning")),
    "mummy_lord": _page(187, 17, 9, "2d10+4", 1, (4, 0, 3, 5, 9, 3), rider=("3d6", "necrotic"),
                        sting=Sting("6d6+4", "psychic", 17, "wisdom")),
    "purple_worm": _page(247, 18, 14, "3d6+9", 2, (9, -2, 11, -5, 4, -3), sting=Sting("10d6", "poison"), **_NO_TOXIN),
    "iron_golem": _page(252, 20, 12, "3d8+7", 2, (7, -1, 5, -4, 0, -5), rider=("3d6", "fire")),
    "balor": _page(287, 19, 14, "3d8+7", 2, (8, 2, 12, 5, 9, 6), rider=("3d12", "fire")),
    "pit_fiend": _page(337, 21, 14, "4d8+7", 4, (8, 8, 7, 6, 10, 7), sting=Sting("6d6", "fire")),
    "lich": _page(315, 20, 12, "4d12", 3, (0, 10, 10, 12, 9, 3)),
}  # fmt: skip


_ELEMENTS = ("acid", "cold", "fire", "lightning", "thunder")
# Defences, breath and what the party learns, where the 2024 page says something else.
_MORE: dict[str, dict[str, Any]] = {
    "stirge": {"trait": "Latches on and drinks: once it bites, it rarely misses the same victim again."},
    "giant_centipede": {"trait": "A weak bite, but whoever is bitten is poisoned until its next turn."},
    "venomous_snake": {"trait": "Quick to strike, and its venom burns (1d6 poison with every bite)."},
    "cockatrice": {"trait": "A bite that can begin to turn you to stone (Constitution DC 11 or restrained)."},
    "lion": {"trips": 0, "trait": "Two rending blows a turn, and a roar that shakes the heart (Wisdom DC 11). Better with a "
                      "mate nearby."},
    "imp": {"resists": ("cold",),
            "trait": "A stinger with 2d6 venom. Fire and poison do nothing to it, and spells slide off."},
    "spy": {"trait": "Poisoned blades and bolts: 2d6 with every hit."},
    "ankheg": {"blast": ("4d6", 12, 6, "sprays a line of acid", "acid", "front"),
               "trait": "Bursts from the ground, bites with acid, and sprays it down your front rank (Dexterity DC 12)."},
    "will_o_wisp": {"resists": ("acid", "cold", "fire", "necrotic", *_WEAPONS)},
    "ettercap": {"poisons": 0, "trait": "Two strikes a turn, and whoever it bites is sick until its next turn. "
                                        "It keeps spiders."},
    "winter_wolf": {"trait": "Breathes killing cold over the party (Constitution DC 12) and drags down what it bites."},
    "phase_spider": {"trait": "Steps out of nowhere to bite twice, with 2d8 venom each time."},
    "doppelganger": {"trait": "Wears a friend's face until the first blow. What it looks like after that is worse "
                              "(Wisdom DC 12 or frightened)."},
    "bearded_devil": {"trait": "A glaive, and a beard that poisons. Fire does nothing, cold does half."},
    "ghost": {"resists": (*_ELEMENTS, *_WEAPONS),
              "trait": "Two withering touches a turn, and a face that stops the heart (Wisdom DC 13). Blades of any kind "
                       "do half."},
    "wraith": {"resists": ("acid", "cold", "fire", *_WEAPONS),
               "trait": "Drinks your life: maximum HP lost until a long rest. Weapons of any kind do half; radiance "
                        "hurts it in full."},
    "air_elemental": {"resists": ("lightning", *_WEAPONS), "immune": ("poison", "thunder"),
                      "trait": "A living storm. Weapons and lightning do it half harm, thunder none."},
    "earth_elemental": {"trait": "Walking bedrock. Thunder shatters it."},
    "fire_elemental": {"resists": _WEAPONS,
                       "trait": "Living flame: whoever stands near it burns. Fire does nothing to it and weapons do half."},
    "water_elemental": {"resists": ("acid", "fire"),
                        "trait": "A wave that hits back, knocks you down and pulls you under. Acid and fire do half."},
    "medusa": {"gaze": (13, "meets the medusa's eyes and begins to turn to stone"),
               "trait": "Meet her eyes and turn to stone (Constitution DC 13 or restrained). Her hair bites, too."},
    "vrock": {"poisons": 15,
              "trait": "A vulture demon with venom on its claws (3d6 a hit) and in its spores (Constitution DC 15). "
                       "Spells slide off."},
    "oni": {"kind": "fiend", "magic_resist": False, "resists": ("cold",), "blast": None,
            "trait": "Heals 10 a turn, and its claws wither what they touch. Cold does half."},
    "assassin": {"trait": "Three poisoned blades a turn: 5d6 with every hit, and you're sick with it until its next turn."},
    "hydra": {"fearless": True, "regenerates": (20, "burned"),
              "trait": "Five heads, five bites, and it heals 20 a turn as they regrow. Fire stops that."},
    "stone_golem": {"trait": "Two hammering fists that hit harder than stone should. Spells slide off it."},
    "archmage": {"immune": ("psychic",),
                 "trait": "Opens with a cone of cold (Constitution DC 17), then four bursts of raw magic a turn. Spells "
                          "slide off."},
    "vampire": {  "trait": "Grave cold in every blow, a bite that drinks your life, and three spells shrugged off."},
    "storm_giant": {"blast": ("10d10", 18, 5, "calls down a storm of lightning", "lightning", None),
                    "trait": "Calls down lightning on the party (Dexterity DC 18). Lightning and thunder do nothing to it, "
                             "cold does half."},
    "mummy_lord": {"dread": 17},
    "purple_worm": {"trait": "Swallows heroes whole; its stinger carries 10d6 venom."},
    "iron_golem": {"blast": ("10d10", 18, 6, "breathes a cloud of poison gas", "poison", None),
                   "trait": "Breathes poison (Constitution DC 18). Fire mends it, and spells slide off."},
    "pit_fiend": {"legendary": 4,
                  "trait": "Four attacks a turn, poisoned fangs and an aura of dread (Wisdom DC 21). It refuses to lose "
                           "four times."},
    "lich": {"magic_resist": False, "legendary": 4, "paralyses": 20, "resists": ("cold", "lightning"),
             "immune": ("necrotic", "poison"),
             "trait": "Bursts of killing magic, a touch that paralyses (Constitution DC 20), and four refusals to die."},
}  # fmt: skip
for _key, _changes in _MORE.items():
    PACK.setdefault(_key, {}).update(_changes)

# Breath and gas are held off with the body, not the feet.
BY_CONSTITUTION = frozenset(
    "young_white_dragon young_green_dragon winter_wolf iron_golem archmage lich".split()
)


def blast_save(key: str) -> str:
    """The saving throw against its breath, blast or roar."""
    return "constitution" if key in BY_CONSTITUTION else _fact(key, "blast_save") or "dexterity"


def _fact(key: str, name: str) -> Any:
    """What the page says of this monster, wherever its row is."""
    from dndllm26.game.monsters import MONSTERS

    return getattr(MONSTERS[key], name) if key in MONSTERS else OLDER.get(key, {}).get(name)


def rider_of(key: str) -> tuple[str, str] | None:
    return _fact(key, "rider")


def sting_of(key: str) -> Sting | None:
    return _fact(key, "sting")


def sickens(key: str) -> bool:
    return bool(_fact(key, "sick"))


def drops(key: str) -> bool:
    return bool(_fact(key, "drops"))
