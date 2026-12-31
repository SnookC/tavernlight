"""What a path or a class leaves the player to choose: a Battle Master's maneuvers, a Hunter's prey,
a sorcerer's Metamagic, a warlock's Invocations.

Nobody is stuck with a choice to make: places left open are filled with a sensible pick. Choices
sit on the sheet under PICKS. A Hunter may change theirs between fights; a maneuver given up for
another takes one of the swaps that come with learning new ones.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from sqlmodel import Session

from dndllm26.core.errors import ConflictError, ValidationError
from dndllm26.db.models import Character
from dndllm26.game.feat_magic import EACH_LEVEL as EACH_LEVEL_OF_FEAT
from dndllm26.game.feat_magic import TOGETHER
from dndllm26.game.path_moves import MANEUVERS
from dndllm26.game.path_pools import pools_of
from dndllm26.game.paths import path_of
from dndllm26.game.folk import folk_of
from dndllm26.game.story_spells import EVERY_SPELL as SPELLS

PICKS = "path_picks"
SWAPS = "path_swaps"
NEW_MANEUVERS = (7, 10, 15)
Options = dict[str, tuple[str, str]]  # key: (name, what it does), the first ones by default
FREELY = "Change it between fights whenever you like."


@dataclass(frozen=True)
class Choice:
    path: str  # the path that offers it, or the class
    level: int
    label: str
    note: str
    options: Options | Callable[[Character], Options]
    count: Callable[[int], int] = lambda _level: 1
    free: bool = True  # may be changed whenever there's no fight on
    swaps: str = ""  # otherwise: when one may be given up for another
    needs: str = ""  # something else that has to have been chosen first

    def open_to(self, character: Character) -> Options:
        return self.options(character) if callable(self.options) else self.options


def _maneuvers_known(level: int) -> int:
    return 3 + 2 * sum(level >= at for at in NEW_MANEUVERS)


def _discoveries(character: Character) -> Options:
    """Magical Discoveries: what a bard of Lore may learn from clerics, druids and wizards."""
    from dndllm26.game.spell_lists import class_list, top_level

    best = top_level("Bard", character.level)
    own = set(class_list("Bard"))
    found = dict.fromkeys(
        [*_BORROWED, *(key for klass in ("Wizard", "Cleric", "Druid") for key in class_list(klass))]
    )
    keys = [key for key in found if SPELLS[key].level <= best and key not in own]
    ordered = [*(key for key in keys if key in _BORROWED),
               *sorted((key for key in keys if key not in _BORROWED),
                       key=lambda key: (-SPELLS[key].level, SPELLS[key].name))]  # fmt: skip
    return {
        key: (
            f"{SPELLS[key].name} "
            f"({f'level {SPELLS[key].level}' if SPELLS[key].level else 'cantrip'})",
            SPELLS[key].text,
        )
        for key in ordered
    }


def _forms(character: Character) -> Options:
    from dndllm26.game.wild_shape import forms_for

    return forms_for(character)


def _shapes_known(level: int) -> int:
    from dndllm26.game.wild_shape import shapes_known

    return shapes_known(level)


def a_night_brings(character: Character, sheet: dict[str, Any]) -> None:
    """After a long rest a druid may know another beast in place of one."""
    if character.character_class == "Druid":
        _set_swaps(sheet, "wild_form", 1)


def _kinds(*names: str) -> Options:
    return {name: (name.capitalize(), f"{name.capitalize()} damage") for name in names}


FOR_GOOD = "This choice is for good."
EACH_LEVEL = "One can be swapped with each new level."


def _metamagic_known(level: int) -> int:
    return 6 if level >= 17 else 4 if level >= 10 else 2


def _invocations_known(level: int) -> int:
    steps = ((1, 1), (2, 3), (5, 5), (7, 6), (9, 7), (12, 8), (15, 9), (18, 10))
    return max(count for at, count in steps if level >= at)


# (name, what it does, from which level, what it builds on)
INVOCATIONS: dict[str, tuple[str, str, int, str]] = {
    "agonizing_blast": ("Agonizing Blast", "Your Charisma bonus on each beam of Eldritch Blast",
                        2, ""),
    "repelling_blast": ("Repelling Blast", "A beam that hits throws a foe in the front line to the "
                        "back lane, when nobody of yours fights there", 2, ""),
    "armor_of_shadows": ("Armor of Shadows", "Mage Armor on yourself, without a slot", 1, ""),
    "eldritch_mind": ("Eldritch Mind", "Advantage on saves to hold a spell", 1, ""),
    "fiendish_vigor": ("Fiendish Vigor", "False Life without a slot, always 12 temporary HP", 2,
                       ""),
    "devils_sight": ("Devil's Sight", "You see in any darkness", 2, ""),
    "one_with_shadows": ("One with Shadows", "In the dark, turn invisible as an action until you "
                         "attack or cast", 5, ""),
    "mask_of_many_faces": ("Mask of Many Faces", "Disguise Self at will, in the story", 2, ""),
    "misty_visions": ("Misty Visions", "Silent Image at will, in the story", 2, ""),
    "otherworldly_leap": ("Otherworldly Leap", "Jump three times as far, in the story", 2, ""),
    "ascendant_step": ("Ascendant Step", "Levitate at will, in the story", 5, ""),
    "whispers_of_the_grave": ("Whispers of the Grave", "Speak with the dead at will, in the story",
                              7, ""),
    "visions_of_distant_realms": ("Visions of Distant Realms", "An unseen eye goes where you send "
                                  "it, in the story", 9, ""),
    "witch_sight": ("Witch Sight", "You see through shapes and illusions, in the story", 15, ""),
    "pact_of_the_tome": ("Pact of the Tome", "Three more cantrips, from any class", 1, ""),
    "pact_of_the_blade": ("Pact of the Blade", "Fight with any melee weapon, using Charisma", 1,
                          ""),
    "thirsting_blade": ("Thirsting Blade", "Attack twice with your pact weapon", 5,
                        "pact_of_the_blade"),
    "eldritch_smite": ("Eldritch Smite", "Spend a pact slot on a hit: 1d8 force and 1d8 more a "
                       "slot level, and the foe goes down", 5, "pact_of_the_blade"),
    "lifedrinker": ("Lifedrinker", "Once a turn your pact weapon deals 1d6 more, and a hit die can "
                    "heal you", 9, "pact_of_the_blade"),
    "devouring_blade": ("Devouring Blade", "Attack three times", 12, "thirsting_blade"),
}  # fmt: skip


def _invocations(character: Character) -> Options:
    chosen = _sheet(character).get(PICKS, {}).get("invocations", [])
    return {
        key: (name, text)
        for key, (name, text, level, base) in INVOCATIONS.items()
        if character.level >= level and (not base or base in chosen)
    }


def _any_cantrip(character: Character) -> Options:
    own = set(_sheet(character).get("cantrips", []))
    return {
        key: (spell.name, spell.text) for key, spell in SPELLS.items()
        if spell.level == 0 and key not in own
    }  # fmt: skip


def _from_the_book(level: int) -> Callable[[Character], Options]:
    def found(character: Character) -> Options:
        from dndllm26.game.spell_lists import spellbook

        return {
            key: (SPELLS[key].name, SPELLS[key].text) for key in spellbook(character)
            if SPELLS[key].level == level and not SPELLS[key].reaction
        }  # fmt: skip

    return found


_BORROWED = ("fireball", "spirit_guardians", "counterspell", "shield", "haste")


_FIRST = ("precision_attack", "trip_attack", "riposte", "menacing_attack", "parry",
          "feinting_attack", "rally", "goading_attack", "pushing_attack")  # fmt: skip
CHOICES: dict[str, Choice] = {
    "maneuvers": Choice(
        "battle_master", 3, "Maneuvers", "What you can spend superiority dice on.",
        {key: MANEUVERS[key] for key in sorted(
            MANEUVERS, key=lambda key: _FIRST.index(key) if key in _FIRST else len(_FIRST))},
        _maneuvers_known, free=False,
        swaps="A maneuver can be swapped at levels 7, 10 and 15.",
    ),
    "prey": Choice(
        "hunter", 3, "Hunter's Prey", FREELY,
        {
            "colossus_slayer": ("Colossus Slayer", "Once a turn 1d8 more to a foe that's already "
                                "hurt"),
            "horde_breaker": ("Horde Breaker", "Once a turn a second swing, at another foe"),
        },
    ),
    "tactics": Choice(
        "hunter", 7, "Defensive Tactics", FREELY,
        {
            "multiattack_defense": ("Multiattack Defense", "A foe that hits you has disadvantage "
                                    "on its other attacks that turn"),
            "escape_the_horde": ("Escape the Horde", "Parting swings at you have disadvantage"),
        },
    ),
    "beast": Choice(
        "beast_master", 3, "Your beast", FREELY,
        {
            "beast_of_the_land": ("Beast of the Land", "A wolf or the like: tougher, hits harder, "
                                  "and its first strike in a fight can knock a foe down"),
            "beast_of_the_sky": ("Beast of the Sky", "A hawk or the like: it strikes the back "
                                 "lane too"),
        },
    ),
    "discoveries": Choice(
        "lore", 6, "Magical Discoveries", "Spells from the cleric, druid and wizard lists, always "
        "ready.", _discoveries, lambda _level: 2, free=False,
        swaps="A discovery can be swapped with each new level.",
    ),
    "wild_form": Choice(
        "Druid", 2, "Your beast shapes", "What you can become with Wild Shape. The first one that fights is on the first "
        "button in a fight. One shape can be swapped for another after each long rest.", _forms, _shapes_known,
        free=False, swaps="One shape can be swapped for another after each long rest.",
    ),
    "terrain": Choice(
        "land", 3, "Your land", "It decides your circle's spells and, later, what you resist. "
        + FREELY,
        {
            "temperate": ("Temperate", "Misty Step, Shocking Grasp, Sleep; later Lightning Bolt. "
                          "Resist lightning at level 10"),
            "arid": ("Arid", "Blur, Burning Hands, Fire Bolt; later Fireball and Blight. Resist "
                     "fire at level 10"),
            "polar": ("Polar", "Hold Person, Ray of Frost; later Ice Storm and Cone of Cold. "
                      "Resist cold at level 10"),
            "tropical": ("Tropical", "Acid Splash, Ray of Sickness, Web; later Stinking Cloud, "
                         "Polymorph and Insect Plague. Resist poison at level 10"),
        },
    ),
    "element": Choice(
        "draconic", 6, "Your element", "You resist it, and its spells hit harder. " + FREELY,
        _kinds("fire", "acid", "cold", "lightning", "poison"),
    ),
    "resilience": Choice(
        "fiend", 10, "Fiendish Resilience", "The damage you resist. " + FREELY,
        _kinds("fire", "cold", "necrotic", "poison", "psychic", "radiant", "acid", "lightning",
               "thunder"),
    ),
    # --- Whole classes ------------------------------------------------------------------------
    "divine_order": Choice(
        "Cleric", 1, "Divine Order", FOR_GOOD,
        {
            "protector": ("Protector", "Trained with martial weapons and heavy armour"),
            "thaumaturge": ("Thaumaturge", "One more cantrip, and your Wisdom bonus on Arcana and "
                            "Religion"),
        },
        free=False, swaps=FOR_GOOD,
    ),
    "blessed_strikes": Choice(
        "Cleric", 7, "Blessed Strikes", FOR_GOOD,
        {
            "potent_spellcasting": ("Potent Spellcasting", "Your Wisdom bonus on cantrip damage"),
            "divine_strike": ("Divine Strike", "Once a turn a weapon hit deals 1d8 more (2d8 from "
                              "level 14)"),
        },
        free=False, swaps=FOR_GOOD,
    ),
    "primal_order": Choice(
        "Druid", 1, "Primal Order", FOR_GOOD,
        {
            "warden": ("Warden", "Trained with martial weapons and medium armour"),
            "magician": ("Magician", "One more cantrip, and your Wisdom bonus on Arcana and "
                         "Nature"),
        },
        free=False, swaps=FOR_GOOD,
    ),
    "elemental_fury": Choice(
        "Druid", 7, "Elemental Fury", FOR_GOOD,
        {
            "potent_spellcasting": ("Potent Spellcasting", "Your Wisdom bonus on cantrip damage"),
            "primal_strike": ("Primal Strike", "Once a turn a hit with a weapon or in beast form "
                              "deals 1d8 more of an element (2d8 from level 15)"),
        },
        free=False, swaps=FOR_GOOD,
    ),
    "tactical_master": Choice(
        "Fighter", 9, "Tactical Master", "The mastery your weapon uses. " + FREELY,
        {
            "own_mastery": ("The weapon's own", "Whatever your weapon does best"),
            "sap": ("Sap", "Disadvantage on the foe's next attack"),
            "push": ("Push", "The foe reels"),
            "slow": ("Slow", "The foe can't run away"),
        },
    ),
    "metamagic": Choice(
        "Sorcerer", 2, "Metamagic", "Ways to bend a spell, for sorcery points.",
        {
            "quickened_spell": ("Quickened Spell", "2 points: a spell takes only a bonus action"),
            "empowered_spell": ("Empowered Spell", "1 point: roll the poorest dice of a damage "
                                "spell again, as many as your Charisma bonus"),
            "heightened_spell": ("Heightened Spell", "2 points: disadvantage on a foe's save"),
            "twinned_spell": ("Twinned Spell", "1 point: a spell that takes in more from a higher "
                              "slot takes in one more"),
            "seeking_spell": ("Seeking Spell", "1 point: a spell attack that misses is rolled "
                              "again, by itself"),
            "transmuted_spell": ("Transmuted Spell", "1 point: a spell changes its element when "
                                 "the foe shrugs it off, by itself"),
            "subtle_spell": ("Subtle Spell", "1 point: cast without a word or a gesture, in the "
                             "story"),
        },
        _metamagic_known, free=False, swaps=EACH_LEVEL,
    ),
    "invocations": Choice(
        "Warlock", 1, "Eldritch Invocations", "Your patron's gifts.", _invocations,
        _invocations_known, free=False, swaps=EACH_LEVEL,
    ),
    "tome": Choice(
        "Warlock", 1, "Book of Shadows", "Three cantrips from any class. " + FREELY, _any_cantrip,
        lambda _level: 3, needs="pact_of_the_tome",
    ),
    "mastered_1": Choice(
        "Wizard", 18, "Spell Mastery: level 1", "Cast it as often as you like. " + FREELY,
        _from_the_book(1),
    ),
    "mastered_2": Choice(
        "Wizard", 18, "Spell Mastery: level 2", "Cast it as often as you like. " + FREELY,
        _from_the_book(2),
    ),
    "signature": Choice(
        "Wizard", 20, "Signature Spells", "Always ready, and free once between rests. " + FREELY,
        _from_the_book(3), lambda _level: 2,
    ),
}  # fmt: skip


def _sheet(character: Character) -> dict[str, Any]:
    return json.loads(character.resources_json or "{}")


def _lineages() -> dict[str, Choice]:
    from dndllm26.game.folk import CHOICE_LABELS, OPTIONS

    return {
        key: Choice(folk, 1, label, note, OPTIONS[key], free=False,
                    swaps="You are what you were born: this can't be changed.")
        for key, (folk, label, note) in CHOICE_LABELS.items()
    }  # fmt: skip


def _from_feats() -> dict[str, Choice]:
    from dndllm26.game.feat_magic import choice_table

    return {key: Choice(**facts) for key, facts in choice_table().items()}


CHOICES.update(_lineages())
CHOICES.update(_from_feats())


def _open(character: Character, sheet: dict[str, Any]) -> dict[str, Choice]:
    """The choices this hero has reached. Asked many times over for every answer, so the hero's
    path, class, folk, feats and fighting styles are looked up once."""
    mine = {
        sheet.get("subclass"), character.character_class, folk_of(character),
        *sheet.get("feats", []), sheet.get("fighting_style"),
    }  # fmt: skip
    made = sheet.get(PICKS, {}).values()
    return {
        key: choice
        for key, choice in CHOICES.items()
        if choice.path in mine and character.level >= choice.level
        and (not choice.needs or any(choice.needs in found for found in made))
    }  # fmt: skip


def swaps_left(sheet: dict[str, Any], key: str) -> int:
    """How many picks of this choice may still be given up. Older saves kept one number."""
    held = sheet.get(SWAPS, 0)
    if isinstance(held, dict):
        return int(held.get(key, 0))
    return int(held or 0) if key in {"maneuvers", "discoveries"} else 0


def _set_swaps(sheet: dict[str, Any], key: str, count: int) -> None:
    held = sheet.get(SWAPS, 0)
    old = held if isinstance(held, dict) else {
        one: swaps_left(sheet, one) for one in ("maneuvers", "discoveries")
        if swaps_left(sheet, one)
    }  # fmt: skip
    sheet[SWAPS] = {**old, key: max(0, count)}


def picks(character: Character, key: str) -> list[str]:
    """What this hero has chosen, open places filled with the usual picks."""
    sheet = _sheet(character)
    choice = _open(character, sheet).get(key)
    return _picks(character, sheet, key, choice) if choice is not None else []


def _picks(character: Character, sheet: dict[str, Any], key: str, choice: Choice) -> list[str]:
    options = choice.open_to(character)
    chosen = [one for one in sheet.get(PICKS, {}).get(key, []) if one in options]
    rest = [one for one in options if one not in chosen]
    return [*chosen, *rest][: choice.count(character.level)]


def picked(character: Character, one: str) -> bool:
    sheet = _sheet(character)
    return any(one in _picks(character, sheet, key, choice)
               for key, choice in _open(character, sheet).items())  # fmt: skip


def learn(character: Character, old_level: int, new_level: int) -> None:
    """A new level brings the chance to swap a pick: a maneuver, a discovery, Metamagic."""
    sheet = _sheet(character)
    levels = max(0, new_level - old_level)
    fresh = {
        "maneuvers": sum(old_level < at <= new_level for at in NEW_MANEUVERS)
        if sheet.get("subclass") == "battle_master" else 0,
        "discoveries": max(0, new_level - max(6, old_level))
        if sheet.get("subclass") == "lore" else 0,
        "metamagic": levels if character.character_class == "Sorcerer" and old_level >= 2 else 0,
        "invocations": levels if character.character_class == "Warlock" else 0,
        **{key: levels for key, choice in CHOICES.items()
           if choice.path in sheet.get("feats", []) and choice.swaps == EACH_LEVEL_OF_FEAT},
        **{key: levels for key in ("holy_cantrips", "green_cantrips")
           if CHOICES[key].path == sheet.get("fighting_style")},
    }  # fmt: skip
    if not any(fresh.values()):
        return
    for key, count in fresh.items():
        if count:
            _set_swaps(sheet, key, swaps_left(sheet, key) + count)
    character.resources_json = json.dumps(sheet)


def choose(
    session: Session, campaign_id: int, character_id: int, key: str, wanted: list[str]
) -> Character:
    from dndllm26.game.combat import active_encounter

    character = session.get(Character, character_id)
    if character is None or character.campaign_id != campaign_id:
        raise ConflictError("That hero is not in this campaign.")
    sheet = _sheet(character)
    choice = _open(character, sheet).get(key)
    if choice is None:
        raise ConflictError(f"{character.name} has no such choice to make.")
    if active_encounter(session, campaign_id):
        raise ConflictError("Choose between fights.")
    wanted = list(dict.fromkeys(wanted))
    if unknown := [one for one in wanted if one not in choice.open_to(character)]:
        raise ValidationError(f"{unknown[0]} isn't one of the choices.")
    if len(wanted) > choice.count(character.level):
        raise ValidationError(f"{character.name} can have {choice.count(character.level)}.")
    before = sheet.get(PICKS, {}).get(key, [])
    lost = len([one for one in before if one not in wanted])
    if lost and not choice.free:
        swaps = swaps_left(sheet, key)
        if lost > swaps:
            raise ConflictError(choice.swaps)
        _set_swaps(sheet, key, swaps - lost)
        if other := TOGETHER.get(key):  # the feat's cantrips and its spell share one swap a level
            _set_swaps(sheet, other, swaps_left(sheet, other) - lost)
    sheet[PICKS] = {**sheet.get(PICKS, {}), key: wanted}
    character.resources_json = json.dumps(sheet)
    session.add(character)
    session.commit()
    session.refresh(character)
    return character


def cards_for(character: Character, owner: str) -> list[dict[str, Any]]:
    """The choices a path, or a class, leaves open."""
    sheet = _sheet(character)
    return [
        _choice_card(character, sheet, key, choice)
        for key, choice in _open(character, sheet).items()
        if choice.path == owner
    ]


def path_card(character: Character) -> dict[str, Any] | None:
    """The hero's path for the Party sheet: what it gives, what's to come, what's left today."""
    from dndllm26.game.allies import beast_hp

    sheet = _sheet(character)
    path = path_of(sheet.get("subclass"))
    if path is None:
        return None
    return {
        "name": path.name,
        "summary": path.summary,
        "features": [
            {"level": level, "name": name, "text": text, "reached": level <= character.level}
            for level, name, text in path.features
        ],
        "pools": [
            *pools_of(character, sheet),
            *(
                [{"name": "Your beast's HP", "left": beast[0], "most": beast[1]}]
                if (beast := beast_hp(character))
                else []
            ),
        ],
        "notes": _notes(character, sheet),
        "choices": cards_for(character, str(sheet.get("subclass"))),
    }


def _notes(character: Character, sheet: dict[str, Any]) -> list[str]:
    """What the day has brought: visions, an omen, how much is left of a wizard's ward."""
    from dndllm26.game.path_magic import ward_most
    from dndllm26.game.portents import portents_of

    found = []
    if sheet.get("subclass") == "divination":
        seen = portents_of(sheet)
        found.append(f"Portents: {', '.join(map(str, seen))}" if seen else "No portents left")
    if omen := sheet.get("omen"):
        found.append(f"Today's omen: {omen}")
    if most := ward_most(character):
        found.append(f"Arcane Ward: {int(sheet.get('arcane_ward', most))} of {most}")
    return found


def _choice_card(
    character: Character, sheet: dict[str, Any], key: str, choice: Choice
) -> dict[str, Any]:
    options = choice.open_to(character)
    return {
        "key": key,
        "label": choice.label,
        "note": choice.note,
        "count": choice.count(character.level),
        "options": [{"key": one, "name": name, "text": text}
                    for one, (name, text) in options.items()],
        "chosen": picks(character, key),
        "fixed": []
        if choice.free or swaps_left(sheet, key) > 0
        else [one for one in sheet.get(PICKS, {}).get(key, []) if one in options],
    }  # fmt: skip
