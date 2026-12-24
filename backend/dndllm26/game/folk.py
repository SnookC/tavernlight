"""Who a hero is born as, by the 2024 rules (the wording is our own): what each folk can do, the
lineages some of them choose between, and how it works in a fight. Half-elves and half-orcs, which
the new rules leave out, stay as they were.

The choices are in path_choices.py, the moves in path_moves.py and the uses in path_pools.py, with
those of classes and paths. The older traits (luck, sturdiness, breath) are in ancestry.py.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from dndllm26.db.models import Character

Trait = tuple[int, str, str]


@dataclass(frozen=True)
class Folk:
    note: str  # one line for the hero creator
    traits: tuple[Trait, ...]
    speed: int = 30
    dark: int = 0  # how far they see in the dark, in feet
    resists: tuple[str, ...] = ()
    skills: tuple[str, ...] = ()
    choice: str = ""  # the choice they make once, see LINEAGES


FOLK: dict[str, Folk] = {
    "Aasimar": Folk(
        "Mortal, with a spark of the heavens: healing hands, light, and wings or worse from "
        "level 3.",
        (
            (1, "Celestial Resistance", "Half damage from necrotic and radiant."),
            (1, "Healing Hands", "Once a day, an action heals a friend for as many d4s as your "
             "proficiency bonus."),
            (1, "Light Bearer", "You know the Light cantrip."),
            (3, "Celestial Revelation", "Once a day, a bonus action shows what you are for the "
             "rest of the fight: wings, a searing light, or a shroud of dread. Once a turn you "
             "deal your proficiency bonus more, radiant or necrotic."),
        ),
        dark=60, resists=("necrotic", "radiant"),
    ),
    "Dragonborn": Folk(
        "Scales, breath and pride. Choose the dragon: it decides your breath and what can't hurt "
        "you much.",
        (
            (1, "Draconic Ancestry", "Half damage from your dragon's element."),
            (1, "Breath Weapon", "Breathe your element at every foe in reach: 1d10, 2d10 from "
             "level 5, 3d10 from 11, 4d10 from 17, half on a Dexterity save. As often as your "
             "proficiency bonus between long rests."),
            (5, "Draconic Flight", "Once a day, a bonus action spreads spectral wings until the "
             "fight ends."),
        ),
        dark=60, choice="dragon",
    ),
    "Dwarf": Folk(
        "Sturdy: one more hit point a level, and poison hardly bites.",
        (
            (1, "Dwarven Resilience", "Half damage from poison, and advantage on saves against "
             "it."),
            (1, "Dwarven Toughness", "One more hit point every level."),
            (1, "Stonecunning", "With a hand on stone you feel what moves within 60 feet, in the "
             "story."),
        ),
        dark=120, resists=("poison",),
    ),
    "Elf": Folk(
        "Graceful and hard to charm. Choose a lineage for its magic.",
        (
            (1, "Fey Ancestry", "Advantage on saves against being charmed."),
            (1, "Keen Senses", "Trained in Perception."),
            (1, "Trance", "Four hours of trance are a night's sleep, so the camp is better "
             "watched: advantage on the Perception check if something comes."),
            (3, "Lineage magic", "A spell of your lineage, once a day without a slot, and a "
             "second one from level 5."),
        ),
        dark=60, skills=("Perception",), choice="elven_lineage",
    ),
    "Gnome": Folk(
        "Small, clever, and hard to fool with magic. Choose forest or rock.",
        ((1, "Gnomish Cunning", "Advantage on Intelligence, Wisdom and Charisma saves."),),
        dark=60, choice="gnomish_lineage",
    ),
    "Goliath": Folk(
        "Seven feet of mountain folk, with a gift from the giants. Choose which.",
        (
            (1, "Powerful Build", "You carry twice as much, and count as bigger than you are, in the "
             "story."),
            (5, "Large Form", "Once a day, a bonus action makes you Large for the fight: "
             "advantage on shoves and grapples."),
        ),
        speed=35, choice="giant",
    ),
    "Halfling": Folk(
        "Small, brave and Lucky: a natural 1 on your d20 is rolled again.",
        (
            (1, "Luck", "A natural 1 on your d20 is rolled again."),
            (1, "Brave", "Advantage on saves against fear."),
            (1, "Halfling Nimbleness", "You slip past bigger folk, in the story."),
            (1, "Naturally Stealthy", "In a fight you can hide behind a friend in the front "
             "lane."),
        ),
    ),
    "Human": Folk(
        "Resourceful: Heroic Inspiration every morning, one more skill and one more origin feat.",
        (
            (1, "Resourceful", "You wake from each long rest with Heroic Inspiration."),
            (1, "Skillful", "One more skill of your choice."),
            (1, "Versatile", "An origin feat of your choice."),
        ),
    ),
    "Orc": Folk(
        "Relentless: a rush of adrenaline, and one refusal to fall each day.",
        (
            (1, "Adrenaline Rush", "As a bonus action, rush to either lane and gain your "
             "proficiency bonus in temporary HP. As often as your proficiency bonus between "
             "rests."),
            (1, "Relentless Endurance", "Once a day, drop to 1 HP instead of 0."),
        ),
        dark=120,
    ),
    "Tiefling": Folk(
        "A fiend somewhere in the family. Choose the legacy for its magic and what can't hurt you "
        "much.",
        (
            (1, "Otherworldly Presence", "You know the Thaumaturgy cantrip."),
            (3, "Fiendish magic", "A spell of your legacy, once a day without a slot, and a second "
             "one from level 5."),
        ),
        dark=60, choice="legacy",
    ),
    "Half-Elf": Folk(
        "Between two worlds, and hard to charm.",
        ((1, "Fey Ancestry", "Advantage on saves against being charmed."),),
        dark=60,
    ),
    "Half-Orc": Folk(
        "Once a long rest, stays up on 1 HP instead of dropping.",
        (
            (1, "Relentless Endurance", "Once a day, drop to 1 HP instead of 0."),
            (1, "Menacing", "Trained in Intimidation."),
        ),
        dark=60, skills=("Intimidation",),
    ),
}  # fmt: skip


@dataclass(frozen=True)
class Lineage:
    name: str
    text: str
    resists: tuple[str, ...] = ()
    magic: tuple[tuple[int, str], ...] = ()  # (level, spell); cantrips at 1
    speed: int = 0
    dark: int = 0


def _dragon(colour: str, element: str) -> Lineage:
    return Lineage(colour, f"You breathe {element}, and it does you half damage.", (element,))


LINEAGES: dict[str, dict[str, Lineage]] = {
    "dragon": {
        "red": _dragon("Red", "fire"), "gold": _dragon("Gold", "fire"),
        "brass": _dragon("Brass", "fire"), "black": _dragon("Black", "acid"),
        "copper": _dragon("Copper", "acid"), "blue": _dragon("Blue", "lightning"),
        "bronze": _dragon("Bronze", "lightning"), "green": _dragon("Green", "poison"),
        "silver": _dragon("Silver", "cold"), "white": _dragon("White", "cold"),
    },
    "elven_lineage": {
        "high_elf": Lineage(
            "High Elf", "Prestidigitation, Detect Magic from level 3 and Misty Step from 5.",
            magic=((1, "prestidigitation"), (3, "detect_magic"), (5, "misty_step")),
        ),
        "wood_elf": Lineage(
            "Wood Elf", "Druidcraft, Longstrider from level 3 and Pass without Trace from 5. Five "
            "feet faster.", speed=35,
            magic=((1, "druidcraft"), (3, "longstrider"), (5, "pass_without_trace")),
        ),
        "drow": Lineage(
            "Drow", "Dancing Lights, and Faerie Fire from level 3. You see twice as far in the "
            "dark.", dark=120, magic=((1, "dancing_lights"), (3, "faerie_fire")),
        ),
    },
    "gnomish_lineage": {
        "forest_gnome": Lineage(
            "Forest Gnome", "Minor Illusion, and Speak with Animals always ready.",
            magic=((1, "minor_illusion"), (1, "speak_with_animals")),
        ),
        "rock_gnome": Lineage(
            "Rock Gnome", "Mending and Prestidigitation, and a knack for tiny clockwork toys.",
            magic=((1, "mending"), (1, "prestidigitation")),
        ),
    },
    "legacy": {
        "infernal": Lineage(
            "Infernal", "Half damage from fire. Fire Bolt, and Hellish Rebuke from level 3.",
            ("fire",), ((1, "fire_bolt"), (1, "thaumaturgy"), (3, "hellish_rebuke")),
        ),
        "abyssal": Lineage(
            "Abyssal", "Half damage from poison. Poison Spray, Ray of Sickness from level 3 and "
            "Hold Person from 5.", ("poison",),
            ((1, "poison_spray"), (1, "thaumaturgy"), (3, "ray_of_sickness"),
             (5, "hold_person")),
        ),
        "chthonic": Lineage(
            "Chthonic", "Half damage from necrotic. Chill Touch, False Life from level 3 and Ray "
            "of Enfeeblement from 5.", ("necrotic",),
            ((1, "chill_touch"), (1, "thaumaturgy"), (3, "false_life"),
             (5, "ray_of_enfeeblement")),
        ),
    },
    "giant": {
        "stone": Lineage("Stone's Endurance", "By itself, when a blow lands hard: 1d12 + your "
                         "Constitution bonus less."),
        "fire": Lineage("Fire's Burn", "A weapon hit deals 1d10 fire more."),
        "frost": Lineage("Frost's Chill", "A weapon hit deals 1d6 cold more and hobbles the foe."),
        "hill": Lineage("Hill's Tumble", "A weapon hit knocks the foe prone."),
        "cloud": Lineage("Cloud's Jaunt", "As a bonus action, be in the other lane at once."),
        "storm": Lineage("Storm's Thunder", "By itself, when a foe hurts you: 1d8 thunder back."),
    },
}  # fmt: skip
CHOICE_LABELS = {
    "dragon": ("Dragonborn", "Draconic ancestry", "The dragon in your blood."),
    "elven_lineage": ("Elf", "Elven lineage", "Whose magic you grew up with."),
    "gnomish_lineage": ("Gnome", "Gnomish lineage", "Forest or rock."),
    "legacy": ("Tiefling", "Fiendish legacy", "Where the fiend in the family came from."),
    "giant": ("Goliath", "Giant ancestry", "As often as your proficiency bonus between long "
              "rests."),
}  # fmt: skip
OPTIONS = {
    choice: {key: (one.name, one.text) for key, one in found.items()}
    for choice, found in LINEAGES.items()
}


_SPELT = {name.casefold(): name for name in FOLK}


def creator_note(name: str) -> str:
    """The line under the ancestry in the hero creator."""
    folk = FOLK[name]
    return folk.note + (f" Sees {folk.dark} feet in the dark." if folk.dark else "")


def folk_of(character: Character) -> str:
    """The ancestry as the tables spell it, "" for one we don't know."""
    return _SPELT.get((character.ancestry or "").casefold(), "")


def lineage_key(character: Character) -> str:
    from dndllm26.game.path_choices import picks

    found = FOLK.get(folk_of(character))
    return next(iter(picks(character, found.choice)), "") if found and found.choice else ""


def lineage(character: Character) -> Lineage | None:
    found = FOLK.get(folk_of(character))
    if found is None or not found.choice:
        return None
    return LINEAGES[found.choice].get(lineage_key(character))


def born_resistances(character: Character) -> set[str]:
    found, kind = FOLK.get(folk_of(character)), lineage(character)
    return {*(found.resists if found else ()), *(kind.resists if kind else ())}


def dark_sight(character: Character) -> int:
    found, kind = FOLK.get(folk_of(character)), lineage(character)
    return max(found.dark if found else 0, kind.dark if kind else 0)


def born_magic(character: Character) -> list[str]:
    """The spells a hero's folk gives them, cantrips first."""
    found = ["light"] if folk_of(character) == "Aasimar" else []
    if kind := lineage(character):
        found += [spell for level, spell in kind.magic if character.level >= level]
    return found


def born_pool(character: Character, spell: str) -> str:
    """The once-a-day casting a lineage spell comes with."""
    kind = lineage(character)
    level = next((at for at, one in (kind.magic if kind else ()) if one == spell), 0)
    return f"lineage_{level}" if level in {3, 5} and character.level >= level else ""


def set_lineage(resources: dict[str, Any], ancestry: str, wanted: str | None) -> None:
    """Write a new hero's lineage on their sheet, if it's one their folk has."""
    choice = FOLK[ancestry].choice if ancestry in FOLK else ""
    if choice and wanted in LINEAGES[choice]:
        resources["path_picks"] = {**resources.get("path_picks", {}), choice: [wanted]}


def chosen_lineage(ancestry: str, resources_json: str) -> str | None:
    choice = FOLK[ancestry].choice if ancestry in FOLK else ""
    picked = json.loads(resources_json or "{}").get("path_picks", {}).get(choice, [])
    return str(picked[0]) if picked else None


def folk_card(character: Character) -> dict[str, Any] | None:
    """The hero's folk for the Party sheet, in the same shape as the class's card."""
    from dndllm26.game.path_choices import cards_for
    from dndllm26.game.path_pools import pools_owned

    name = folk_of(character)
    if not name:
        return None
    kind = lineage(character)
    traits = [
        {"level": level, "name": trait, "text": text, "reached": level <= character.level}
        for level, trait, text in FOLK[name].traits
    ]
    if far := dark_sight(character):
        traits.insert(
            0,
            {
                "level": 1,
                "name": "Darkvision",
                "text": f"You see {far} feet in the dark.",
                "reached": True,
            },
        )
    if kind is not None:
        traits.insert(0, {"level": 1, "name": kind.name, "text": kind.text, "reached": True})
    sheet = json.loads(character.resources_json or "{}")
    return {
        "name": f"{name} traits", "summary": FOLK[name].note, "features": traits,
        "pools": pools_owned(character, sheet, name), "notes": [],
        "choices": cards_for(character, name), "acts": [],
    }  # fmt: skip


def trait_lines(character: Character) -> list[str]:
    """What the storyteller should know, one line a trait."""
    name = folk_of(character)
    if not name:
        return []
    kind = lineage(character)
    found = [f"{kind.name} ({kind.text.rstrip('.')})"] if kind else []
    return found + [
        f"{trait} ({text.rstrip('.')})"
        for level, trait, text in FOLK[name].traits if character.level >= level
    ]  # fmt: skip
