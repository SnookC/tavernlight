"""Fighting styles: fighters choose one at level 1, paladins and rangers at level 2."""

from __future__ import annotations

import json
from typing import Any

from sqlmodel import Session, select

from dndllm26.core.errors import ConflictError, ValidationError
from dndllm26.db.models import Character, Turn

STYLES: dict[str, dict[str, str]] = {
    "defense": {"name": "Defense", "summary": "+1 AC while you wear armour."},
    "dueling": {
        "name": "Dueling",
        "summary": "+2 damage with a melee weapon held in one hand.",
    },
    "archery": {"name": "Archery", "summary": "+2 to hit with bows, crossbows and slings."},
    "great_weapon_fighting": {
        "name": "Great Weapon Fighting",
        "summary": "With two hands on a melee weapon, a 1 or 2 on its damage dice counts as 3.",
    },
    "protection": {
        "name": "Protection",
        "summary": "Once a round your shield spoils an attack on a friend beside you: the foe has "
        "disadvantage.",
    },
    "interception": {
        "name": "Interception",
        "summary": "Once a round you take 1d10 + your proficiency bonus off a hit on a friend "
        "beside you.",
    },
    "blind_fighting": {
        "name": "Blind Fighting",
        "summary": "The dark is no trouble to you in a fight.",
    },
    "unarmed_fighting": {
        "name": "Unarmed Fighting",
        "summary": "Your fists deal 1d8 with nothing in your hands, 1d6 with a shield.",
    },
    "two_weapon_fighting": {
        "name": "Two-Weapon Fighting",
        "summary": "Your off-hand attacks add your ability bonus to their damage.",
    },
    "thrown_weapon_fighting": {
        "name": "Thrown Weapon Fighting",
        "summary": "+2 damage with weapons made for throwing: daggers, handaxes, javelins, spears.",
    },
    "blessed_warrior": {
        "name": "Blessed Warrior",
        "summary": "Two cleric cantrips of your choice, cast with your Charisma. Paladins only.",
    },
    "druidic_warrior": {
        "name": "Druidic Warrior",
        "summary": "Two druid cantrips of your choice, cast with your Wisdom. Rangers only.",
    },
}
ONLY_FOR = {"blessed_warrior": "Paladin", "druidic_warrior": "Ranger"}
SECOND_STYLE, SECOND_STYLE_LEVEL = "second_style", 7
STYLE_LEVEL = {"Fighter": 1, "Paladin": 2, "Ranger": 2}
COMPANION_STYLE = {"Fighter": "defense", "Paladin": "protection", "Ranger": "archery"}


def style_of(resources: dict[str, Any] | str | None) -> str | None:
    if isinstance(resources, str):
        try:
            resources = json.loads(resources or "{}")
        except json.JSONDecodeError:
            return None
    value = (resources or {}).get("fighting_style")
    return str(value) if value else None


def styles_of(resources: dict[str, Any] | str | None) -> list[str]:
    """Every style a hero knows: a Champion learns a second one."""
    if isinstance(resources, str):
        try:
            resources = json.loads(resources or "{}")
        except json.JSONDecodeError:
            return []
    held = resources or {}
    return [str(held[key]) for key in ("fighting_style", SECOND_STYLE) if held.get(key)]


def knows_style(resources: dict[str, Any] | str | None, key: str) -> bool:
    return key in styles_of(resources)


def _styles_due(character: Character) -> int:
    level = STYLE_LEVEL.get(character.character_class)
    if level is None or character.level < level:
        return 0
    path = json.loads(character.resources_json or "{}").get("subclass")
    return 2 if path == "champion" and character.level >= SECOND_STYLE_LEVEL else 1


def needs_style(character: Character) -> bool:
    return len(styles_of(character.resources_json)) < _styles_due(character)


def _apply(character: Character, key: str) -> None:
    resources = json.loads(character.resources_json or "{}")
    resources[SECOND_STYLE if resources.get("fighting_style") else "fighting_style"] = key
    character.resources_json = json.dumps(resources)


def choose_style(session: Session, campaign_id: int, character_id: int, key: str) -> Character:
    character = session.get(Character, character_id)
    if character is None or character.campaign_id != campaign_id:
        raise ConflictError("That hero is not in this campaign.")
    if key not in STYLES:
        raise ValidationError("That is not a fighting style this game knows.")
    if knows_style(character.resources_json, key):
        raise ConflictError(f"{character.name} already fights in that style.")
    if ONLY_FOR.get(key, character.character_class) != character.character_class:
        raise ConflictError(f"{STYLES[key]['name']} is for {ONLY_FOR[key].lower()}s.")
    if not needs_style(character):
        raise ConflictError(
            f"{character.name} already has a fighting style."
            if style_of(character.resources_json)
            else f"{character.name} can't choose a fighting style yet."
        )
    _apply(character, key)
    session.add(character)
    session.add(
        Turn(
            campaign_id=campaign_id,
            speaker="System",
            content=f"{character.name} fights in the {STYLES[key]['name']} style. {STYLES[key]['summary']}",
        )
    )
    session.commit()
    session.refresh(character)
    return character


def assign_companion_styles(session: Session, campaign_id: int) -> None:
    for character in session.exec(
        select(Character).where(Character.campaign_id == campaign_id)
    ).all():
        if character.role != "protagonist" and needs_style(character):
            _apply(
                character,
                "great_weapon_fighting"
                if style_of(character.resources_json)
                else COMPANION_STYLE[character.character_class],
            )
            session.add(character)


def armor_bonus(character: Character) -> int:
    """Defense: +1 AC in armour."""
    from dndllm26.game.armor import worn_armor

    return 1 if knows_style(character.resources_json, "defense") and worn_armor(character) else 0


def attack_bonus(character: Character) -> int:
    """Archery: +2 to hit with a ranged weapon."""
    from dndllm26.game.weapons import is_ranged

    return 2 if knows_style(character.resources_json, "archery") and is_ranged(character) else 0


def damage_bonus(character: Character) -> int:
    """Dueling: +2 damage with a melee weapon in one hand. Thrown Weapon Fighting: +2 with one that
    flies."""
    from dndllm26.game.feat_fights import grip_of
    from dndllm26.game.weapons import THROWN, main_weapon

    if knows_style(character.resources_json, "thrown_weapon_fighting"):
        return 2 if main_weapon(character)[0] in THROWN else 0
    if not knows_style(character.resources_json, "dueling") or not main_weapon(character)[0]:
        return 0
    grip = grip_of(character)
    return 2 if grip.melee and not grip.two_handed else 0
