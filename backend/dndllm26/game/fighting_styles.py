"""Fighting styles: fighters choose one at level 1, paladins and rangers at level 2."""

from __future__ import annotations

import json
from typing import Any

from sqlmodel import Session, select

from dndllm26.core.errors import ConflictError, ValidationError
from dndllm26.db.models import Character, Turn

STYLES: dict[str, dict[str, str]] = {
    "defense": {"name": "Defense", "summary": "+1 AC in fights."},
    "dueling": {"name": "Dueling", "summary": "+2 damage with your weapon hits."},
    "archery": {"name": "Archery", "summary": "+2 to hit in fights."},
    "two_weapon_fighting": {
        "name": "Two-Weapon Fighting",
        "summary": "Your off-hand attacks add your ability bonus to their damage.",
    },
}
STYLE_LEVEL = {"Fighter": 1, "Paladin": 2, "Ranger": 2}
COMPANION_STYLE = {"Fighter": "defense", "Paladin": "defense", "Ranger": "archery"}


def style_of(resources: dict[str, Any] | str | None) -> str | None:
    if isinstance(resources, str):
        try:
            resources = json.loads(resources or "{}")
        except json.JSONDecodeError:
            return None
    value = (resources or {}).get("fighting_style")
    return str(value) if value else None


def needs_style(character: Character) -> bool:
    level = STYLE_LEVEL.get(character.character_class)
    return (
        level is not None
        and character.level >= level
        and style_of(character.resources_json) is None
    )


def _apply(character: Character, key: str) -> None:
    resources = json.loads(character.resources_json or "{}")
    resources["fighting_style"] = key
    character.resources_json = json.dumps(resources)


def choose_style(session: Session, campaign_id: int, character_id: int, key: str) -> Character:
    character = session.get(Character, character_id)
    if character is None or character.campaign_id != campaign_id:
        raise ConflictError("That hero is not in this campaign.")
    if key not in STYLES:
        raise ValidationError("That is not a fighting style this game knows.")
    if style_of(character.resources_json):
        raise ConflictError(f"{character.name} already has a fighting style.")
    if not needs_style(character):
        raise ConflictError(f"{character.name} can't choose a fighting style yet.")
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
            _apply(character, COMPANION_STYLE[character.character_class])
            session.add(character)


def armor_bonus(style: str | None) -> int:
    return 1 if style == "defense" else 0


def attack_bonus(style: str | None) -> int:
    return 2 if style == "archery" else 0


def damage_bonus(style: str | None) -> int:
    return 2 if style == "dueling" else 0
