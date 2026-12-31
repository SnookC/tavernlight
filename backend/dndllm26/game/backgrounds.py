"""Backgrounds: who the hero was before adventuring. By the 2024 rules each raises ability scores,
teaches two skills and brings an origin feat (feats.py). Folk Hero and Outlander are older ones."""

from __future__ import annotations

import json
from typing import Any

BACKGROUNDS: dict[str, dict[str, Any]] = {
    "acolyte": {
        "name": "Acolyte",
        "skills": ["Insight", "Religion"],
        "abilities": ["intelligence", "wisdom", "charisma"],
        "summary": "Raised in a temple; knows the rites and the faithful.",
    },
    "guild_artisan": {
        "name": "Artisan",
        "skills": ["Investigation", "Persuasion"],
        "abilities": ["strength", "dexterity", "intelligence"],
        "summary": "Learned a trade in a workshop, and what things are worth.",
    },
    "charlatan": {
        "name": "Charlatan",
        "skills": ["Deception", "Sleight of Hand"],
        "abilities": ["dexterity", "constitution", "charisma"],
        "summary": "A con artist with a false identity ready to wear.",
    },
    "criminal": {
        "name": "Criminal",
        "skills": ["Sleight of Hand", "Stealth"],
        "abilities": ["dexterity", "constitution", "intelligence"],
        "summary": "Knows the underworld and how to slip past the watch.",
    },
    "entertainer": {
        "name": "Entertainer",
        "skills": ["Acrobatics", "Performance"],
        "abilities": ["strength", "dexterity", "charisma"],
        "summary": "A performer; you can always find a stage and a crowd.",
    },
    "farmer": {
        "name": "Farmer",
        "skills": ["Animal Handling", "Nature"],
        "abilities": ["strength", "constitution", "wisdom"],
        "summary": "Grew up close to the land, with beasts and long days.",
    },
    "guard": {
        "name": "Guard",
        "skills": ["Athletics", "Perception"],
        "abilities": ["strength", "intelligence", "wisdom"],
        "summary": "Stood watch on walls and gates, one eye on each side.",
    },
    "guide": {
        "name": "Guide",
        "skills": ["Stealth", "Survival"],
        "abilities": ["dexterity", "constitution", "wisdom"],
        "summary": "Knows wild country, and brings people through it alive.",
    },
    "hermit": {
        "name": "Hermit",
        "skills": ["Medicine", "Religion"],
        "abilities": ["constitution", "wisdom", "charisma"],
        "summary": "Lived apart for years, with time to think and to heal.",
    },
    "merchant": {
        "name": "Merchant",
        "skills": ["Animal Handling", "Persuasion"],
        "abilities": ["constitution", "intelligence", "charisma"],
        "summary": "Rode with caravans, buying low and selling high.",
    },
    "noble": {
        "name": "Noble",
        "skills": ["History", "Persuasion"],
        "abilities": ["strength", "intelligence", "charisma"],
        "summary": "Born to a family of rank; doors open, and grudges follow.",
    },
    "sage": {
        "name": "Sage",
        "skills": ["Arcana", "History"],
        "abilities": ["constitution", "intelligence", "wisdom"],
        "summary": "Years among books; you know where to look things up.",
    },
    "sailor": {
        "name": "Sailor",
        "skills": ["Acrobatics", "Perception"],
        "abilities": ["strength", "dexterity", "wisdom"],
        "summary": "Crossed the sea before the mast, and drank in every port.",
    },
    "scribe": {
        "name": "Scribe",
        "skills": ["Investigation", "Perception"],
        "abilities": ["dexterity", "intelligence", "wisdom"],
        "summary": "Copied books and accounts, and missed no mistakes.",
    },
    "soldier": {
        "name": "Soldier",
        "skills": ["Athletics", "Intimidation"],
        "abilities": ["strength", "dexterity", "constitution"],
        "summary": "Served in a company; soldiers still salute your rank.",
    },
    "wayfarer": {
        "name": "Wayfarer",
        "skills": ["Insight", "Sleight of Hand"],
        "abilities": ["dexterity", "wisdom", "charisma"],
        "summary": "Grew up on the streets, living on wits and small luck.",
    },
    "folk_hero": {
        "name": "Folk Hero",
        "skills": ["Animal Handling", "Survival"],
        "abilities": ["strength", "constitution", "wisdom"],
        "summary": "Common folk remember the day you stood up for them.",
    },
    "outlander": {
        "name": "Outlander",
        "skills": ["Athletics", "Survival"],
        "abilities": ["strength", "constitution", "wisdom"],
        "summary": "Grew up in the wilds; you can always find food and the way.",
    },
}


OWN, OWN_PAST = "own", "own_past"  # a background of the player's own making (2024 Gameplay Toolbox)


def _read(resources: dict[str, Any] | str | None) -> dict[str, Any]:
    if isinstance(resources, str):
        try:
            resources = json.loads(resources or "{}")
        except json.JSONDecodeError:
            return {}
    return resources if isinstance(resources, dict) else {}


def past_info(resources: dict[str, Any] | str | None) -> dict[str, Any] | None:
    """The hero's background, from the list or their own: its name, skills, abilities and summary."""
    key, held = background_of(resources), _read(resources)
    return held[OWN_PAST] if key == OWN else BACKGROUNDS[key] if key else None


def own_feat(resources: dict[str, Any] | str | None) -> str:
    """The origin feat of a background that the player has made."""
    return str(_read(resources)[OWN_PAST]["feat"]) if background_of(resources) == OWN else ""


def own_tool(resources: dict[str, Any] | str | None) -> str:
    """Its tool: a trade of crafting.py, or "thieves"."""
    return (
        str(_read(resources)[OWN_PAST].get("tool", "")) if background_of(resources) == OWN else ""
    )


def raises_for(
    key: str | None,
    character_class: str,
    *,
    two: str | None = None,
    one: str | None = None,
    even: bool = False,
    own: dict[str, Any] | None = None,
) -> dict[str, int]:
    """What a background adds to a new hero's scores: 2 and 1, or 1 to each of its three. What the
    player left open goes where the class needs it most."""
    from dndllm26.game.catalog import ABILITIES, usual_raises

    past = own if key == OWN else BACKGROUNDS.get(key or "")
    among = past["abilities"] if past else list(ABILITIES)
    if even and key:
        return {ability: 1 for ability in among}
    usual = usual_raises(character_class, among)
    first = two if two in among else next(iter(usual))
    rest = [ability for ability in [*usual, *among] if ability != first]
    return {first: 2, (one if one in among and one != first else rest[0]): 1}


def background_of(resources: dict[str, Any] | str | None) -> str | None:
    held = _read(resources)
    value = held.get("background")
    if value == OWN:
        return OWN if isinstance(held.get(OWN_PAST), dict) else None
    return str(value) if value in BACKGROUNDS else None


def apply_background(
    sheet: dict[str, Any], key: str | None, own: dict[str, Any] | None = None
) -> dict[str, Any]:
    """Add the background's skills to a freshly built sheet and note it in the resources."""
    info = own if key == OWN else BACKGROUNDS.get(key or "")
    if not key or info is None:
        return sheet
    sheet["skills"] = list(dict.fromkeys([*sheet["skills"], *info["skills"]]))
    sheet["resources"] = {
        **sheet["resources"], "background": key, **({OWN_PAST: own} if key == OWN else {}),
    }  # fmt: skip
    return sheet
