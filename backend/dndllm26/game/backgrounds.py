"""Backgrounds: who the hero was before adventuring. Each adds two skill proficiencies."""

from __future__ import annotations

import json
from typing import Any

BACKGROUNDS: dict[str, dict[str, Any]] = {
    "acolyte": {
        "name": "Acolyte",
        "skills": ["Insight", "Religion"],
        "summary": "Raised in a temple; knows the rites and the faithful.",
    },
    "criminal": {
        "name": "Criminal",
        "skills": ["Deception", "Stealth"],
        "summary": "Knows the underworld and how to slip past the watch.",
    },
    "folk_hero": {
        "name": "Folk Hero",
        "skills": ["Animal Handling", "Survival"],
        "summary": "Common folk remember the day you stood up for them.",
    },
    "noble": {
        "name": "Noble",
        "skills": ["History", "Persuasion"],
        "summary": "Born to a family of rank; doors open, and grudges follow.",
    },
    "sage": {
        "name": "Sage",
        "skills": ["Arcana", "History"],
        "summary": "Years among books; you know where to look things up.",
    },
    "soldier": {
        "name": "Soldier",
        "skills": ["Athletics", "Intimidation"],
        "summary": "Served in a company; soldiers still salute your rank.",
    },
    "outlander": {
        "name": "Outlander",
        "skills": ["Athletics", "Survival"],
        "summary": "Grew up in the wilds; you can always find food and the way.",
    },
    "charlatan": {
        "name": "Charlatan",
        "skills": ["Deception", "Sleight of Hand"],
        "summary": "A con artist with a false identity ready to wear.",
    },
    "entertainer": {
        "name": "Entertainer",
        "skills": ["Acrobatics", "Performance"],
        "summary": "A performer; you can always find a stage and a crowd.",
    },
    "guild_artisan": {
        "name": "Guild Artisan",
        "skills": ["Insight", "Persuasion"],
        "summary": "A member of a trade guild, with its contacts and dues.",
    },
}


def background_of(resources: dict[str, Any] | str | None) -> str | None:
    if isinstance(resources, str):
        try:
            resources = json.loads(resources or "{}")
        except json.JSONDecodeError:
            return None
    value = (resources or {}).get("background")
    return str(value) if value in BACKGROUNDS else None


def apply_background(sheet: dict[str, Any], key: str | None) -> dict[str, Any]:
    """Add the background's skills to a freshly built sheet and note it in the resources."""
    if not key:
        return sheet
    info = BACKGROUNDS[key]
    sheet["skills"] = list(dict.fromkeys([*sheet["skills"], *info["skills"]]))
    sheet["resources"] = {**sheet["resources"], "background": key}
    return sheet
