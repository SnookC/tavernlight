"""The magic feats bring: Magic Initiate, the Fey- and Shadow-Touched, Ritual Caster, Telekinetic
and Telepathic. These spells are always ready, and most can be cast once a day without a slot.

This is data that path_choices.py, path_pools.py and spell_lists.py build on, so it imports nothing
of theirs as it loads.
"""

from __future__ import annotations

import json
from typing import Any

from dndllm26.db.models import Character
from dndllm26.game.feats import feats_of

# What a feat always gives: (spell, the pool of its free castings; "" for a cantrip).
FEAT_LINES: dict[str, tuple[tuple[str, str], ...]] = {
    "fey_touched": (("misty_step", "fey_step"),),
    "shadow_touched": (("invisibility", "shadow_veil"),),
    "telekinetic": (("mage_hand", ""),),
    "telepathic": (("detect_thoughts", "mind_reading"),),
}
# What the hero chooses: {choice: the pool of its free castings}.
CHOSEN: dict[str, str] = {
    "initiate_cleric_cantrips": "", "initiate_cleric_spell": "initiate_cleric",
    "initiate_druid_cantrips": "", "initiate_druid_spell": "initiate_druid",
    "initiate_wizard_cantrips": "", "initiate_wizard_spell": "initiate_wizard",
    "fey_spell": "fey_spell", "shadow_spell": "shadow_spell", "rituals": "",
}  # fmt: skip
# The cantrips of a Blessed or Druidic Warrior (fighting_styles.py).
STYLE_CANTRIPS = {"blessed_warrior": ("holy_cantrips", "Cleric"),
                  "druidic_warrior": ("green_cantrips", "Druid")}  # fmt: skip
INITIATES = {"cleric": "Cleric", "druid": "Druid", "wizard": "Wizard"}
# The ones a hero has until they choose, first of all what older versions gave.
USUAL = {
    "Cleric": ("sacred_flame", "guidance", "cure_wounds"),
    "Druid": ("produce_flame", "guidance", "healing_word"),
    "Wizard": ("fire_bolt", "light", "magic_missile"),
}
# Level 1 spells of the schools the touched can learn from.
FEY = (
    "sleep", "bless", "charm_person", "command", "hex", "bane", "dissonant_whispers", "heroism",
    "hideous_laughter", "hunters_mark", "compelled_duel", "animal_friendship", "detect_magic",
    "identify", "comprehend_languages", "speak_with_animals", "detect_evil_and_good",
    "detect_poison_and_disease",
)  # fmt: skip
SHADOW = (
    "false_life", "disguise_self", "silent_image", "inflict_wounds", "ray_of_sickness",
    "color_spray", "illusory_script",
)  # fmt: skip
RITUALS = (
    "detect_magic", "comprehend_languages", "find_familiar", "identify", "speak_with_animals",
    "alarm", "unseen_servant", "floating_disk", "purify_food_and_drink",
    "detect_poison_and_disease", "illusory_script",
)  # fmt: skip
# One swap between the two at each new level, as the feat allows.
TOGETHER = {
    f"initiate_{key}_{one}": f"initiate_{key}_{other}"
    for key in INITIATES
    for one, other in (("cantrips", "spell"), ("spell", "cantrips"))
}


def _shown(keys: tuple[str, ...] | list[str]) -> dict[str, tuple[str, str]]:
    from dndllm26.game.story_spells import EVERY_SPELL

    return {key: (EVERY_SPELL[key].name, EVERY_SPELL[key].text) for key in keys}


def _from_list(klass: str, level: int):
    def found(_character: Character) -> dict[str, tuple[str, str]]:
        from dndllm26.game.story_spells import EVERY_SPELL, on_story_list

        first = [key for key in USUAL[klass] if EVERY_SPELL[key].level == level]
        rest = [
            key for key, spell in EVERY_SPELL.items()
            if spell.level == level and key not in first and on_story_list(key, klass)
        ]  # fmt: skip
        return _shown([*first, *sorted(rest)])

    return found


def _weapons(character: Character) -> dict[str, tuple[str, str]]:
    """Weapon Master: every kind the hero can wield, the one in hand first."""
    from dndllm26.game.masteries import MASTERIES, NOTES
    from dndllm26.game.weapons import main_weapon, proficient_with

    held = main_weapon(character)[0]
    kinds = sorted(
        (name for name in MASTERIES if name == held or proficient_with(character, name)),
        key=lambda name: (name != held, name),
    )
    return {
        name: (name.capitalize(), f"{MASTERIES[name].capitalize()}: {NOTES[MASTERIES[name]]}")
        for name in kinds
    }


def _proficiency(level: int) -> int:
    from dndllm26.game.catalog import proficiency_bonus

    return proficiency_bonus(level)


ENERGIES = ("fire", "cold", "poison", "lightning", "necrotic", "psychic", "acid", "radiant",
            "thunder")  # fmt: skip
FREELY = "Change it between fights whenever you like."
FOR_GOOD = "This choice is for good."
EACH_LEVEL = "One of the feat's spells can be swapped with each new level."


def choice_table() -> dict[str, dict[str, Any]]:
    """What the feats leave to choose, for path_choices.Choice."""
    found: dict[str, dict[str, Any]] = {}
    for key, klass in INITIATES.items():
        feat = f"magic_initiate_{key}"
        found[f"initiate_{key}_cantrips"] = {
            "path": feat, "level": 1, "label": f"{klass} cantrips",
            "note": f"Two cantrips from the {klass.lower()}'s list.",
            "options": _from_list(klass, 0), "count": lambda _level: 2, "free": False,
            "swaps": EACH_LEVEL,
        }  # fmt: skip
        found[f"initiate_{key}_spell"] = {
            "path": feat, "level": 1, "label": f"{klass} spell",
            "note": "Always ready, once a day without a slot, and with any slots you have.",
            "options": _from_list(klass, 1), "free": False, "swaps": EACH_LEVEL,
        }  # fmt: skip
    for style, (choice, klass) in STYLE_CANTRIPS.items():
        found[choice] = {
            "path": style, "level": 1, "label": f"{klass} cantrips",
            "note": f"Two cantrips from the {klass.lower()}'s list.",
            "options": _from_list(klass, 0), "count": lambda _level: 2, "free": False,
            "swaps": "One can be swapped with each new level.",
        }  # fmt: skip
    return found | {
        "fey_spell": {
            "path": "fey_touched", "level": 1, "label": "Fey-Touched spell",
            "note": "Beside Misty Step: one spell of enchantment or divination.",
            "options": lambda _character: _shown(FEY), "free": False, "swaps": FOR_GOOD,
        },
        "shadow_spell": {
            "path": "shadow_touched", "level": 1, "label": "Shadow-Touched spell",
            "note": "Beside Invisibility: one spell of illusion or necromancy.",
            "options": lambda _character: _shown(SHADOW), "free": False, "swaps": FOR_GOOD,
        },
        "rituals": {
            "path": "ritual_caster", "level": 1, "label": "Rituals",
            "note": "As many as your proficiency bonus, always ready.",
            "options": lambda _character: _shown(RITUALS), "count": _proficiency, "free": False,
            "swaps": FOR_GOOD,
        },
        "mastered_weapon": {
            "path": "weapon_master", "level": 1, "label": "Mastered weapon", "note": FREELY,
            "options": _weapons,
        },
        "energies": {
            "path": "boon_energy_resistance", "level": 1, "label": "Energies",
            "note": "Two kinds of damage that do you half. " + FREELY,
            "options": {one: (one.capitalize(), f"Half damage from {one}") for one in ENERGIES},
            "count": lambda _level: 2,
        },
        "initiative_swap": {
            "path": "alert", "level": 1, "label": "Initiative Swap",
            "note": "What you do once everyone's place in the fight is rolled. " + FREELY,
            "options": {
                "keep_place": ("Keep your place", "You act when you act"),
                "give_place": ("Let a friend go first", "The slowest companion takes your place, "
                               "and you theirs"),
                "take_place": ("Go first yourself", "You take the place of the quickest companion "
                               "ahead of you"),
            },
        },
        "crushing": {
            "path": "crusher", "level": 1, "label": "Crusher's shove", "note": FREELY,
            "options": {
                "hold_close": ("Keep them close", "Foes stay where they are"),
                "drive_back": ("Drive them back", "Once a turn a hit with a blunt weapon sends the "
                               "foe to the back lane"),
            },
        },
        "brawling": {
            "path": "tavern_brawler", "level": 1, "label": "Brawler's shove", "note": FREELY,
            "options": {
                "shove_back": ("Drive them back", "Once a turn a hit with bare hands sends the foe "
                               "to the back lane"),
                "stay_close": ("Keep them close", "Foes stay where they are"),
            },
        },
    }  # fmt: skip


def feat_spells(character: Character) -> list[str]:
    """Every spell the hero's feats keep ready, in the order they were taken, and the cantrips of a
    fighting style that has them."""
    from dndllm26.game.path_choices import CHOICES, picks

    style = json.loads(character.resources_json or "{}").get("fighting_style")
    found: list[str] = []
    if style in STYLE_CANTRIPS:
        found += picks(character, STYLE_CANTRIPS[style][0])
    for feat in feats_of(character.resources_json):
        found += [spell for spell, _pool in FEAT_LINES.get(feat, ())]
        for choice in CHOSEN:
            if CHOICES[choice].path == feat:
                found += picks(character, choice)
    return list(dict.fromkeys(found))


def feat_pools(character: Character, spell: str) -> list[str]:
    """The pools a feat's spell can be cast from without a slot."""
    from dndllm26.game.path_choices import CHOICES, picks
    from dndllm26.game.story_spells import EVERY_SPELL

    feats = feats_of(character.resources_json)
    if not feats or not EVERY_SPELL[spell].level:
        return []
    found = [
        pool for feat in feats for one, pool in FEAT_LINES.get(feat, ()) if one == spell and pool
    ]  # fmt: skip
    found += [
        pool for choice, pool in CHOSEN.items()
        if pool and CHOICES[choice].path in feats and spell in picks(character, choice)
    ]  # fmt: skip
    if "ritual_caster" in feats:
        from dndllm26.game.story_magic import is_ritual

        if is_ritual(spell):
            found.append("quick_ritual")
    return found


def energies(character: Character) -> set[str]:
    """Boon of Energy Resistance: the two kinds of damage that do half."""
    if "boon_energy_resistance" not in json.loads(character.resources_json or "{}").get(
        "feats", []
    ):
        return set()
    from dndllm26.game.path_choices import picks

    return set(picks(character, "energies"))
