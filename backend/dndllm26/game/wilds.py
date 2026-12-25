"""What walks the wilds: when the encounter check comes up on the road, this says who or what it is. The land
decides who can be met, a die decides how hard it will be, and the creature decides whether it wants a fight.
The storyteller gets one line of it; what happens then is up to the player."""

from __future__ import annotations

import random
import re
from collections.abc import Sequence

from dndllm26.game.monsters import MONSTERS, kind_of

LANDS = ("forest", "hills", "mountains", "swamp", "coast", "water", "desert", "arctic", "grassland",
         "underground", "town")  # fmt: skip
# Where the monsters on the referee's list live. The menagerie says so in its own rows.
_HOMES = {
    "forest": "bandit goblin wolf kobold orc brown_bear boar giant_spider owlbear dire_wolf werewolf gnoll troll "
              "hobgoblin bugbear green_hag ettercap shambling_mound young_green_dragon treant stirge giant_centipede "
              "venomous_snake insect_swarm cockatrice will_o_wisp phase_spider bandit_captain spy giant_ape oni",
    "hills": "bandit goblin wolf orc ogre brown_bear boar dire_wolf gnoll hill_giant ettin troll hobgoblin manticore "
             "wyvern harpy griffon berserker bulette stone_giant lion thug veteran bandit_captain young_dragon",
    "mountains": "kobold ogre orc wyvern manticore harpy griffon hell_hound ettin stone_giant troll gargoyle chimera "
                 "young_dragon adult_dragon fire_giant cloud_giant roc berserker dragon_wyrmling air_elemental "
                 "earth_elemental oni",
    "swamp": "lizardfolk zombie ghoul ghast crocodile will_o_wisp green_hag stirge insect_swarm venomous_snake "
             "young_black_dragon hydra troll shambling_mound giant_constrictor black_pudding specter ogre",
    "coast": "bandit sahuagin harpy zombie skeleton ghoul bandit_captain water_elemental storm_giant thug cultist "
             "giant_constrictor crocodile manticore spy",
    "water": "sahuagin water_elemental crocodile storm_giant",
    "desert": "bandit gnoll giant_scorpion lion basilisk mummy mummy_lord venomous_snake insect_swarm "
              "young_blue_dragon ghoul fire_elemental medusa manticore thug giant_centipede bandit_captain",
    "arctic": "wolf dire_wolf winter_wolf young_white_dragon frost_giant brown_bear remorhaz ogre orc berserker troll",
    "grassland": "bandit goblin wolf gnoll orc boar ankheg bulette lion griffon hill_giant ogre hobgoblin thug knight "
                 "veteran guard cockatrice chimera cultist mage bandit_captain gladiator giant_rat",
    "underground": "skeleton zombie kobold goblin giant_rat ghoul ghast shadow specter wight wraith mimic gelatinous_cube "
                   "ochre_jelly black_pudding rust_monster giant_spider giant_centipede minotaur basilisk troll "
                   "purple_worm phase_spider animated_armor flying_sword mummy vampire_spawn stone_golem doppelganger "
                   "flesh_golem stirge ghost lich",
    "town": "bandit thug guard spy cultist giant_rat commoner doppelganger assassin mage priest ghoul imp "
            "bandit_captain gladiator veteran shadow vampire_spawn animated_armor",
}  # fmt: skip
# They have no quarrel with travellers unless somebody starts one.
_GENTLE = frozenset(
    "blink_dog centaur couatl deva unicorn pegasus pseudodragon sprite treant dryad giant_eagle giant_owl giant_elk "
    "merfolk werebear sphinx_of_lore sphinx_of_valor sphinx_of_wonder guardian_naga knight guard commoner scout "
    "noble azer deer elk eagle hawk owl raven cat pony mule goat riding_horse draft_horse warhorse camel mastiff "
    "elephant mammoth giant_goat giant_seahorse young_brass_dragon young_bronze_dragon young_copper_dragon "
    "young_gold_dragon young_silver_dragon adult_brass_dragon adult_bronze_dragon adult_copper_dragon "
    "adult_gold_dragon adult_silver_dragon brass_dragon_wyrmling bronze_dragon_wyrmling copper_dragon_wyrmling "
    "gold_dragon_wyrmling silver_dragon_wyrmling planetar solar satyr druid".split()
)  # fmt: skip
_BY_NIGHT = frozenset(
    "zombie skeleton ghoul ghast shadow specter wight wraith ghost vampire_spawn vampire werewolf wererat bat "
    "giant_bat owl giant_owl will_o_wisp stirge vampire_familiar mummy night_hag".split()
)
_NEVER = frozenset("commoner".split())
_WHERE = (
    ("arctic", r"snow|ice|icy|frozen|glacier|tundra|frost(?:ed|y)?|blizzard"),
    ("water", r"(?:on|across|over) the (?:sea|lake|water|waves)|aboard|on (?:the )?deck|sail(?:ing|s)?|open sea|rowing"),
    ("coast", r"coast|shore|beach|cove|dunes?|harbou?r|cliffs? (?:above|over|by) the sea|tide|bay|salt flats?|wrecks?|wrecked"),
    ("swamp", r"swamps?|marsh(?:es)?|bogs?|fens?|mire|reeds|wetlands?"),
    ("desert", r"deserts?|sands?|oasis|wastes?|badlands"),
    ("underground", r"caves?|caverns?|tunnels?|mines?|crypts?|catacombs?|sewers?|underground|cellars?|dungeons?|barrows?"),
    ("mountains", r"mountains?|peaks?|high pass|the pass|cliffs?|crags?|summit"),
    ("forest", r"forests?|woods?|woodland|trees|grove|thicket|jungle"),
    ("hills", r"hills?|moors?|downs|highlands?|quarry|gorge|valley"),
)  # fmt: skip


def land_of(*texts: str) -> str:
    """The kind of country the words describe, the first text first. The open road if none."""
    for text in texts:
        for land, words in _WHERE:
            if re.search(rf"\b(?:{words})\b", text or "", re.I):
                return land
    return "grassland"


def dwellers(land: str) -> list[str]:
    listed = _HOMES.get(land, "").split()
    return listed + [key for key, monster in MONSTERS.items() if land in monster.lands]


_BEASTS_DO = (
    "stands in the middle of the road over a fresh kill and won't give it up",
    "has been following the smell of the party's food for a while",
    "has young nearby and thinks that the party came too close",
    "is hurt, with a snare or an arrow still in it, and lashes out at anything that moves",
    "is running from something worse, straight at the party",
    "drinks at the only water for miles",
)
_PEOPLE_DO = (
    "have put a tree trunk across the road and call it a toll",
    "argue over a map that is upside down",
    "bury something by the road and didn't expect company",
    "offer help with a wheel that isn't broken",
    "are looking for somebody who matches one of the party a little too well",
    "sit round a fire where a traveller's pack lies open",
)
_THE_DEAD_DO = (
    "walk along the road in step, as if somebody still gave the orders",
    "dig at a grave from the outside",
    "stand where they fell, until something warm comes near",
    "follow a bell that nobody else can hear",
)
_MONSTERS_DO = (
    "has claimed this stretch of road, and the last cart is still here to prove it",
    "waits where the road narrows, badly hidden and very hungry",
    "guards something shiny that it doesn't understand",
    "fights over a carcass with something that has just lost",
    "has a prisoner who is still alive and very quiet",
    "follows at a distance, waiting for somebody to fall behind",
)
_PLANTS_DO = (
    "looks like part of the hedge until somebody brushes past it",
    "has grown over an old signpost, and over whoever stopped to read it",
    "is spreading its roots across the road",
)
_GENTLE_DO = (
    "blocks the way, not to fight but to warn of what is further on",
    "needs a pair of hands, and has thought about how to ask",
    "watches from a distance and wants to know what the party is doing here",
    "is caught or lost, and too proud to say so",
    "shares the road for a while and knows something useful about it",
)


def _doing(key: str, dice: random.Random) -> tuple[str, str]:
    """What they're at, and how they take to strangers."""
    if key in _GENTLE:
        return dice.choice(_GENTLE_DO), "It means no harm unless the party starts it."
    kind = kind_of(key)
    what = dice.choice(
        _THE_DEAD_DO if kind == "undead"
        else _PEOPLE_DO if kind == "humanoid"
        else _BEASTS_DO if kind == "beast"
        else _PLANTS_DO if kind in {"plant", "ooze"}
        else _MONSTERS_DO
    )  # fmt: skip
    roll = dice.randint(1, 10)
    if kind in {"undead", "plant", "ooze"} and 5 < roll < 9:
        roll = 5  # nothing to offer them
    mood = (
        "It's out for blood." if roll <= 5
        else "It would rather have something than a fight: food, coin, or the party gone." if roll <= 8
        else "It hasn't made up its mind: what the party does next decides."
    )  # fmt: skip
    return what, mood


def who_walks(
    land: str, levels: Sequence[int], *, night: bool = False, seed: str = "", avoid: str = "",
) -> tuple[str, int]:  # fmt: skip
    """A creature of this country that the party could meet, and how many. The same seed gives the
    same answer, so the storyteller and the game speak of the same beast."""
    from dndllm26.game.bestiary import TRAITS
    from dndllm26.game.combat import ENEMY_COSTS

    dice = random.Random(seed or None)
    budget = max(1, sum(levels))
    reach = budget * dice.choice((0.4, 0.4, 0.6, 0.6, 0.8, 1.0))
    stems = [
        word.strip().casefold().rstrip("s") for word in avoid.split(",") if len(word.strip()) > 3
    ]
    able = [
        (key, ENEMY_COSTS.get(key, 1)) for key in dict.fromkeys(dwellers(land))
        if key not in _NEVER and ENEMY_COSTS.get(key, 1) <= max(1.0, reach)
        and not any(stem in f"{key} {TRAITS.get(key, '')}".replace("_", " ").casefold() for stem in stems)
        and (night or key not in _BY_NIGHT or land == "underground")
    ]  # fmt: skip
    if not able:
        return "", 0
    # Those who give the party something to think about, rather than a frog on the path.
    near = [one for one in able if one[1] * 4 >= reach] or able
    key, cost = dice.choice(near)
    most = 2 if len(levels) == 1 else 4
    many = max(1, min(most, int(reach // max(1, cost))))
    if kind_of(key) == "dragon" or cost >= 11 or key.startswith("swarm_"):
        many = 1
    return key, many if many == 1 else dice.randint(1, many)


_NUMBERS = {1: "one", 2: "two", 3: "three", 4: "four"}


def on_the_road(
    where: Sequence[str], levels: Sequence[int], *, night: bool = False, seed: str = "", avoid: str = "",
) -> str:  # fmt: skip
    """One line for the storyteller: who is met, what they're at, and how they take to strangers."""
    from dndllm26.game.bestiary import TRAITS
    from dndllm26.game.catalog import ENEMIES
    from dndllm26.game.fate import PLURAL

    land = land_of(*where)
    key, many = who_walks(land, levels, night=night, seed=seed, avoid=avoid)
    if not key:
        return ""
    dice = random.Random(f"{seed}:doing")
    doing, mood = _doing(key, dice)
    name = str(ENEMIES[key]["name"]).lower()
    called = (
        f"{_NUMBERS[many]} {PLURAL[key]}" if many > 1
        else f"{'an' if name[0] in 'aeiou' else 'a'} {name}"
    )  # fmt: skip
    if many > 1:
        doing = _in_plural(doing)
        mood = mood.replace("It's ", "They're ").replace("It hasn't", "They haven't").replace(
            "its mind", "their minds").replace("It means", "They mean").replace("It would", "They would")  # fmt: skip
    elif doing in _PEOPLE_DO:
        called = f"{called} and a few others who'd rather run than fight"
        mood = mood.replace("It's ", "They're ").replace("It hasn't", "They haven't").replace(
            "its mind", "their minds").replace("It would", "They would")  # fmt: skip
    trait = re.sub(r" \([^)]*\)", "", TRAITS.get(key, ""))  # the numbers are the game's business
    about = f" About {'it' if many == 1 else 'them'}: {trait}" if trait else ""
    return f"{called[:1].upper()}{called[1:]} {doing}. {mood}{about}"


_VERBS = {
    "stands": "stand", "has": "have", "is": "are", "drinks": "drink", "waits": "wait", "guards": "guard",
    "fights": "fight", "follows": "follow", "blocks": "block", "needs": "need", "watches": "watch",
    "shares": "share", "won't": "won't", "thinks": "think", "lashes": "lash", "wants": "want", "knows": "know",
    "doesn't": "don't", "looks": "look",
}  # fmt: skip


def _in_plural(doing: str) -> str:
    """ "stands over a kill and won't give it up", when there are two of them."""
    first, _, rest = doing.partition(" ")
    rest = re.sub(
        r"\band (thinks|lashes|wants|knows|has)\b", lambda found: f"and {_VERBS[found[1]]}", rest
    )
    rest = rest.replace("arrow still in it", "arrow still in one of them").replace(
        "that it doesn't", "that they don't"
    )
    return f"{_VERBS.get(first, first)} {rest}"
