"""Subclasses: at level 3 every hero takes a path. What each one gives is in paths.py.

The first path listed for a class is the one companions take. The choice is stored in the
character's resources as "subclass", so it travels with the hero into every fight.
"""

from __future__ import annotations

import json
from typing import Any

from sqlmodel import Session, select

from dndllm26.core.errors import ConflictError, ValidationError
from dndllm26.db.models import Character, Turn
from dndllm26.game.paths import PATHS
from dndllm26.game.spells import SPELLS

SUBCLASS_LEVEL = 3

SUBCLASSES: dict[str, dict[str, dict[str, Any]]] = {
    klass: {
        key: {
            "name": path.name,
            "summary": path.summary,
            "features": [
                {"level": level, "name": name, "text": text} for level, name, text in path.features
            ],
        }
        for key, path in paths.items()
    }
    for klass, paths in PATHS.items()
}

# Paths that teach a skill leave it to be chosen from their list.
PATH_SKILLS = {
    "battle_master": ("Acrobatics", "Animal Handling", "Athletics", "History", "Insight",
                      "Intimidation", "Perception", "Persuasion", "Survival"),
    "fey_wanderer": ("Deception", "Performance", "Persuasion"),
}  # fmt: skip
FREE_SKILLS = {"lore": 3}  # paths that teach skills of any kind
PATH_KIT = {"assassin": ("disguise kit", "poisoner's kit")}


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
    if key in PATH_SKILLS and character.role == "protagonist":
        from dndllm26.game.feats import POOL, SKILL_PICKS

        waiting = int(resources.get(SKILL_PICKS, 0) or 0)
        resources[SKILL_PICKS] = waiting + 1
        if not waiting:  # a free choice still open stays a free choice
            resources[POOL] = list(PATH_SKILLS[key])
    if key in FREE_SKILLS and character.role == "protagonist":
        from dndllm26.game.feats import POOL, SKILL_PICKS

        resources[SKILL_PICKS] = int(resources.get(SKILL_PICKS, 0) or 0) + FREE_SKILLS[key]
        resources.pop(POOL, None)
    character.resources_json = json.dumps(resources)
    from dndllm26.game.portents import foresee

    foresee(character)
    if key in PATH_KIT:
        pack = [str(entry) for entry in json.loads(character.inventory_json or "[]")]
        character.inventory_json = json.dumps(
            [*pack, *(tool for tool in PATH_KIT[key] if tool not in pack)]
        )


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


def crit_threshold(subclass: str | None, level: int = 3) -> int:
    """What a weapon attack has to show on the die for a critical hit."""
    return (18 if level >= 15 else 19) if subclass == "champion" else 20


def heal_bonus(subclass: str | None, spell_id: str, slot: int = 1) -> int:
    """Disciple of Life: healing spells cast with a slot restore 2 + the slot's level more."""
    spell = SPELLS.get(spell_id)
    if subclass != "life" or spell is None or spell.does != "heal":
        return 0
    return 2 + max(1, slot)
