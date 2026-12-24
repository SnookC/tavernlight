"""Subclasses: at level 3 every hero takes a path, each with one feature the engine applies.

The first path listed for a class is the one companions take. The choice is stored in the
character's resources as "subclass", so it travels with the hero into every fight.
"""

from __future__ import annotations

import json
from typing import Any

from sqlmodel import Session, select

from dndllm26.core.errors import ConflictError, ValidationError
from dndllm26.db.models import Character, Turn
from dndllm26.game.dice import RandomSource, roll_formula
from dndllm26.game.spells import SPELLS

SUBCLASS_LEVEL = 3

SUBCLASSES: dict[str, dict[str, dict[str, str]]] = {
    "Barbarian": {
        "berserker": {
            "name": "Path of the Berserker",
            "summary": "Frenzy: while raging, your weapon hits deal 1d6 more damage.",
        },
        "bear": {
            "name": "Totem Warrior (Bear)",
            "summary": "While raging you also take half damage from fire breath, fireballs and life-draining touches.",
        },
    },
    "Bard": {
        "lore": {
            "name": "College of Lore",
            "summary": "Cutting Words: once a round, the first enemy hit on your party is cut by 1d8 (spends a Bardic Inspiration).",
        },
        "valor": {
            "name": "College of Valor",
            "summary": "Trained for battle: +2 AC in fights.",
        },
    },
    "Cleric": {
        "life": {
            "name": "Life Domain",
            "summary": "Disciple of Life: your healing spells restore 2 more HP, plus 1 for each level of the slot.",
        },
        "war": {
            "name": "War Domain",
            "summary": "War Priest: your weapon hits and Sacred Flame deal 1d6 more damage.",
        },
    },
    "Druid": {
        "moon": {
            "name": "Circle of the Moon",
            "summary": "Combat Wild Shape: your beast forms have half as many HP again.",
        },
        "land": {
            "name": "Circle of the Land",
            "summary": "Natural Recovery: once between long rests, a short rest gives back spell slots (up to half your level).",
        },
    },
    "Fighter": {
        "champion": {
            "name": "Champion",
            "summary": "Improved Critical: you crit on a natural 19 or 20.",
        },
        "battle_master": {
            "name": "Battle Master",
            "summary": "Superiority: four times per short rest, a weapon hit deals 1d8 more damage.",
        },
    },
    "Monk": {
        "open_hand": {
            "name": "Way of the Open Hand",
            "summary": "Flurry of Blows knocks foes prone, so they are easier to hit until they get up.",
        },
        "shadow": {
            "name": "Way of Shadow",
            "summary": "Shadow Arts: you can Hide in a fight like a rogue.",
        },
    },
    "Paladin": {
        "devotion": {
            "name": "Oath of Devotion",
            "summary": "Sacred Weapon: +2 to hit in fights.",
        },
        "vengeance": {
            "name": "Oath of Vengeance",
            "summary": "Vow of Enmity: you attack a bloodied foe (below half health) with advantage.",
        },
    },
    "Ranger": {
        "hunter": {
            "name": "Hunter",
            "summary": "Colossus Slayer: your weapon hits deal 1d8 more damage to a foe that is already hurt.",
        },
        "gloom_stalker": {
            "name": "Gloom Stalker",
            "summary": "Dread Ambusher: in the first round of a fight, your weapon hits deal 1d8 more damage.",
        },
    },
    "Rogue": {
        "assassin": {
            "name": "Assassin",
            "summary": "Assassinate: every hit you land in the first round of a fight is a critical hit.",
        },
        "thief": {
            "name": "Thief",
            "summary": "Fast Hands: a healing potion you drink heals the most it can (10 HP).",
        },
    },
    "Sorcerer": {
        "draconic": {
            "name": "Draconic Bloodline",
            "summary": "Draconic Resilience: +1 max HP per level and +2 AC in fights.",
        },
        "wild_magic": {
            "name": "Wild Magic",
            "summary": "Tides of Chaos: your first attack in each fight has advantage.",
        },
    },
    "Warlock": {
        "fiend": {
            "name": "The Fiend",
            "summary": "Dark One's Blessing: when you drop a foe, you regain HP equal to your Charisma bonus plus your level.",
        },
        "archfey": {
            "name": "The Archfey",
            "summary": "Fey Presence: once per short rest, beguile every foe so their blows land softer.",
        },
    },
    "Wizard": {
        "evocation": {
            "name": "School of Evocation",
            "summary": "Your damage spells (fire bolt, magic missile, fireball and the like) add your Intelligence bonus.",
        },
        "abjuration": {
            "name": "School of Abjuration",
            "summary": "Arcane Ward: each fight you start behind a ward that soaks your level + Intelligence bonus in damage.",
        },
    },
}

# Actions a path unlocks on top of the class's own.
SUBCLASS_ACTIONS: dict[str, tuple[str, ...]] = {
    "shadow": ("cunning_hide",),
    "archfey": ("fey_presence",),
}
SUPERIORITY_DICE = 4
EVOCATION_SPELLS = frozenset(
    """fire_bolt ray_of_frost magic_missile burning_hands chromatic_orb witch_bolt scorching_ray
    shatter fireball lightning_bolt ice_storm wall_of_fire vitriolic_sphere fire_shield arcane_hand
    cone_of_cold chain_lightning freezing_sphere sunbeam delayed_blast_fireball prismatic_spray
    sunburst meteor_swarm thunderwave""".split()
)


def subclass_name(key: str | None) -> str:
    for paths in SUBCLASSES.values():
        if key in paths:
            return paths[key]["name"]
    return ""


def subclass_of(resources: dict[str, Any] | str | None) -> str | None:
    if isinstance(resources, str):
        try:
            resources = json.loads(resources or "{}")
        except json.JSONDecodeError:
            return None
    value = (resources or {}).get("subclass")
    return str(value) if value else None


def needs_subclass(character: Character) -> bool:
    return (
        character.level >= SUBCLASS_LEVEL
        and character.character_class in SUBCLASSES
        and subclass_of(character.resources_json) is None
    )


def _apply(character: Character, key: str) -> None:
    resources = json.loads(character.resources_json or "{}")
    resources["subclass"] = key
    if key == "draconic":
        character.max_hp += character.level
        character.current_hp += character.level
    if key == "battle_master":
        resources.setdefault("class_uses", {})["superiority"] = SUPERIORITY_DICE
    character.resources_json = json.dumps(resources)


def choose_subclass(session: Session, campaign_id: int, character_id: int, key: str) -> Character:
    character = session.get(Character, character_id)
    if character is None or character.campaign_id != campaign_id:
        raise ConflictError("That hero is not in this campaign.")
    if character.level < SUBCLASS_LEVEL:
        raise ConflictError(f"Subclasses come at level {SUBCLASS_LEVEL}.")
    if subclass_of(character.resources_json):
        raise ConflictError(f"{character.name} has already chosen a path.")
    paths = SUBCLASSES.get(character.character_class, {})
    if key not in paths:
        raise ValidationError(f"That is not a {character.character_class} path.")
    _apply(character, key)
    session.add(character)
    session.add(
        Turn(
            campaign_id=campaign_id,
            speaker="System",
            content=f"{character.name} follows the {paths[key]['name']}. {paths[key]['summary']}",
        )
    )
    session.commit()
    session.refresh(character)
    return character


def assign_companion_subclasses(session: Session, campaign_id: int) -> list[str]:
    """Companions of level 3 and up who have no path yet take their class's first one."""
    notes = []
    for character in session.exec(
        select(Character).where(Character.campaign_id == campaign_id)
    ).all():
        if character.role == "protagonist" or not needs_subclass(character):
            continue
        key = next(iter(SUBCLASSES[character.character_class]))
        _apply(character, key)
        session.add(character)
        notes.append(f"{character.name} follows the {subclass_name(key)}.")
    return notes


# --- Effects used by the fight engine -------------------------------------------------------


def hit_bonus(
    subclass: str | None,
    *,
    weapon: bool,
    raging: bool,
    round_number: int,
    target_hurt: bool,
    spell_id: str,
    int_mod: int,
    resources: dict[str, Any],
    dice: RandomSource | None = None,
) -> tuple[int, str]:
    """Extra damage a path adds to a hit, and a short note for the fight log ('' if none).

    Battle Masters spend a superiority die from resources["class_uses"]["superiority"].
    """
    if subclass == "berserker" and weapon and raging:
        return roll_formula("1d6", random_source=dice).total, "Frenzy"
    if subclass == "war" and (weapon or spell_id == "sacred_flame"):
        return roll_formula("1d6", random_source=dice).total, "War Priest"
    if subclass == "battle_master" and weapon:
        uses = resources.setdefault("class_uses", {})
        if int(uses.get("superiority", 0)) > 0:
            uses["superiority"] = int(uses["superiority"]) - 1
            return roll_formula("1d8", random_source=dice).total, "superiority die"
    if subclass == "hunter" and weapon and target_hurt:
        return roll_formula("1d8", random_source=dice).total, "Colossus Slayer"
    if subclass == "gloom_stalker" and weapon and round_number <= 1:
        return roll_formula("1d8", random_source=dice).total, "Dread Ambusher"
    if subclass == "evocation" and spell_id in EVOCATION_SPELLS and int_mod > 0:
        return int_mod, "Evocation"
    return 0, ""


def crit_threshold(subclass: str | None) -> int:
    return 19 if subclass == "champion" else 20


def heal_bonus(subclass: str | None, spell_id: str, slot: int = 1) -> int:
    """Disciple of Life: healing spells cast with a slot restore 2 + the slot's level more."""
    spell = SPELLS.get(spell_id)
    if subclass != "life" or spell is None or spell.does != "heal":
        return 0
    return 2 + max(1, slot)


def fight_armor_bonus(subclass: str | None) -> int:
    return 2 if subclass in {"valor", "draconic"} else 0


def fight_attack_bonus(subclass: str | None) -> int:
    return 2 if subclass == "devotion" else 0


def ward_hp(subclass: str | None, level: int, int_mod: int) -> int:
    return max(1, level + int_mod) if subclass == "abjuration" else 0


def wild_shape_hp(subclass: str | None, hp: int) -> int:
    return hp * 3 // 2 if subclass == "moon" else hp
